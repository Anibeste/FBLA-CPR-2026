# Import dependencies for environment variable management and Flask app initialization
from dotenv import load_dotenv
import os
from website import create_app
from pathlib import Path

# Load environment variables from .env file if it exists, enabling configuration management
load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env", override=True)

# Initialize the Flask application instance with factory pattern
app = create_app()

# Entry point: Run the Flask development/production server when script is executed directly
if __name__ == "__main__":
    # Retrieve configuration from environment variables with sensible defaults:
    # - HOST: server address (default: 0.0.0.0 to accept all connections)
    # - PORT: server port (default: 5000, standard Flask port)
    # - FLASK_DEBUG: debug mode flag (default: disabled, enable with "1", "true", "yes", or "on")
    app.run(
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "0").lower() in {"1", "true", "yes", "on"},
    )
