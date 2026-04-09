import os
import json
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from sentence_transformers import SentenceTransformer

class NoveltyScorer:
    def __init__(self, model_name="BAAI/bge-large-en"):
        self.model = SentenceTransformer(model_name)
        
        embeddings_path = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'embeddings', 'embedded_papers.json')
        self.embeddings_path = os.path.abspath(embeddings_path)
        
        self.papers_data = []
        try:
            with open(self.embeddings_path, 'r', encoding='utf-8') as f:
                self.papers_data = json.load(f)
        except FileNotFoundError:
            print("Embeddings not found. Ensure ingestion pipeline is run.")
            
        if self.papers_data:
            self.paper_embeddings = np.array([d["embedding"] for d in self.papers_data])
        else:
            self.paper_embeddings = np.array([])
            
    def score_novelty(self, proposal_text: str):
        if len(self.papers_data) == 0:
            return {"novelty_score": 1.0, "closest_paper": None, "max_similarity": 0.0}
            
        print("Embedding proposal text...")
        if isinstance(proposal_text, list) and len(proposal_text) > 0 and isinstance(proposal_text[0], dict):
            proposal_text = proposal_text[0].get("text", str(proposal_text))
        proposal_text = str(proposal_text)
        proposal_embedding = self.model.encode(proposal_text, normalize_embeddings=True)
        
        print("Computing similarities against paper database...")
        sims = cosine_similarity([proposal_embedding], self.paper_embeddings)[0]
        
        max_idx = np.argmax(sims)
        max_similarity = float(sims[max_idx])
        novelty_score = 1.0 - max_similarity
        
        # Plagiarism score is high if semantic similarity is very high
        # We'll scale it so that similarity > 0.8 starts triggering high plagiarism warnings
        plagiarism_score = max_similarity * 100
        
        closest_paper = self.papers_data[max_idx]["metadata"].copy()
        closest_paper["id"] = self.papers_data[max_idx]["id"]
        
        # FEATURE 5: Generate Radar Data via LLM Comparison
        # We use a summarized prompt to get 5-dimension scores [0-100]
        radar_data = [
            {"subject": "Methodology", "A": 50, "fullMark": 100},
            {"subject": "Objective", "A": 50, "fullMark": 100},
            {"subject": "Dataset", "A": 50, "fullMark": 100},
            {"subject": "Domain", "A": 50, "fullMark": 100},
            {"subject": "Tech Stack", "A": 50, "fullMark": 100},
        ]
        
        try:
            from utils.llm_factory import get_llm
            llm = get_llm(temperature=0) # Deterministic
            
            comparison_prompt = f"""
            Compare these two research ideas and score the NEW PROPOSAL's novelty on a scale of 0-100 across 5 dimensions.
            A score of 100 means the new proposal is completely unique in that dimension compared to the existing paper.
            A score of 0 means it is identical.
            
            EXISTING PAPER:
            Title: {closest_paper.get('title')}
            Abstract: {closest_paper.get('abstract')}
            
            NEW PROPOSAL:
            {proposal_text}
            
            OUTPUT JSON ONLY:
            {{
              "Methodology": 0-100,
              "Objective": 0-100,
              "Dataset": 0-100,
              "Domain": 0-100,
              "Tech Stack": 0-100
            }}
            """
            res = llm.invoke(comparison_prompt)
            # Simple extractor
            import re
            json_match = re.search(r'\{.*\}', res.content.replace('\n', ''))
            if json_match:
                scores = json.loads(json_match.group())
                radar_data = [
                    {"subject": key, "A": val, "fullMark": 100} 
                    for key, val in scores.items() if key in ["Methodology", "Objective", "Dataset", "Domain", "Tech Stack"]
                ]
        except Exception as e:
            print(f"Radar analysis failed (falling back to default): {e}")

        return {
            "novelty_score": round(novelty_score, 3),
            "max_similarity": round(max_similarity, 3),
            "plagiarism_score": round(plagiarism_score, 2),
            "closest_paper": closest_paper,
            "radar_data": radar_data
        }

if __name__ == "__main__":
    scorer = NoveltyScorer()
    res = scorer.score_novelty("This is a brand new approach to AI in healthcare using quantum computing to accelerate convergence.")
    print(res)
