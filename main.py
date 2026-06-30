from fastapi import FastAPI

app=FastAPI()

# Home Route
@app.get("/")
def home():
    return {
        "message":"Welcome to FASTAPI"
    }

# About Route
@app.get("/about")
def about():
    return {
        "message":"This is about"
    }

# Users Route
@app.get("/users")
def users():
    return {
        "users":["Mohit","Rohit"]
    }

# Dynamic Routes - With Path Parameters 
#/users/1
#/users/2
#/users/3



