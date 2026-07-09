from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
# import os 
from config import settings

# from dotenv import load_dotenv

# read the env variables 
# load_dotenv() 

app=FastAPI() 

# setup env 
# SECRET_KEY=os.getenv("SECRET_KEY")
# DB_URL=os.getenv("DB_URL")
# origins=os.getenv("ORIGINS")

# setup env from config file 
origins=settings.origins
DB_URL=settings.DB_URL
SECRET_KEY=settings.SECRET_KEY

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"], # GET,PUT,POST,DELTE
    allow_headers=["*"]  
)

@app.get("/")
def home():
    return{
        "message":"CORS ENABLE API"
    }


