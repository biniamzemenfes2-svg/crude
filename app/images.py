from dotenv import load_dotenv
from imagekitio import imagekitio
import os


load_dotenv()
imagekit = imagekitio(
    public_key=os.getenv("IMAGEKIT_PUBLIC_KEY"),
    private_key=os.getenv("IMAGEKIT_PRIVATE_KEY"),
    url_endpoint=os.getenv("IMAGEKIT_URL")
)