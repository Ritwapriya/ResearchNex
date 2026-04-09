import os
import sys
from dotenv import load_dotenv

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(project_root)
sys.path.append(os.path.join(project_root, 'backend'))

load_dotenv(os.path.join(project_root, '.env'))

from backend.utils.storage_manager import storage

def test_s3():
    print(f"Provider: {storage.provider}")
    print(f"Bucket: {storage.bucket_name}")
    print(f"Using S3: {storage._use_s3}")
    
    test_data = {"test": "connection", "timestamp": os.getpid()}
    key = f"tests/connection_test_{os.getpid()}.json"
    
    print(f"Attempting upload to {key}...")
    result = storage.save_json(test_data, key)
    
    if storage._use_s3:
        print(f"Success! Result key: {result}")
        url = storage.get_file_url(key)
        print(f"Presigned URL: {url}")
    else:
        print("Failed to use S3, likely fell back to local storage.")

if __name__ == "__main__":
    test_s3()
