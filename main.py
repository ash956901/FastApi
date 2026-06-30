from fastapi import FastAPI

app=FastAPI()

## Query Params 

## /users/1?price=100

## Handling case when nothing is given 

@app.get("/users")
def get_users(name: str = None):
    return {
        "Name":name
    }

## Default Values 
@app.get("/products")
def get_products(limit: int =10):
    return {
        "Products":limit
    }

## Multiple Query Params 
@app.get("/items")
def get_users(name:str=None,price:int=0):
    return {
        "name":name,
        "price":price,
    }

