from fastapi import FastAPI

app=FastAPI()

## Dynamic routes

## /users/1
## /users/2 

#Users Route
@app.get("/users/{user_id}")
def get_user(user_id:int):
    return {
        "user_id":user_id
    }


