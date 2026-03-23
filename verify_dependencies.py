try:
    import flask
    import flask_cors
    from huggingface_hub import InferenceClient
    from sentence_transformers import SentenceTransformer
    from dotenv import load_dotenv
    print("All dependencies successfully imported.")
except ImportError as e:
    print(f"ImportError: {e}")
    exit(1)
except Exception as e:
    print(f"Error: {e}")
    exit(1)
