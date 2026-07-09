# import requests 

# response=requests.get("https://jsonplaceholder.typicode.com/posts/1")

# data=response.json() 

# print(data)

from fastapi import FastAPI,HTTPException
import requests 

app=FastAPI() 

# Get all data 
@app.get("/posts")
def get_posts():
    url="https://jsonplaceholder.typicode.com/posts"
    response=requests.get(url).json()
    return response

@app.get("/posts/{post_id}")
def get_post(post_id:int):
    url= f"https://jsonplaceholder.typicode.com/posts/{post_id}"
    response=requests.get(url).json()
    if response.status_code!=200:
        raise HTTPException(status_code=404,detail="page not found")
    return response