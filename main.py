from dotenv import load_dotenv
from website import create_app

# Load environment variables from .env (if present)
load_dotenv()

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
