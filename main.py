from fastapi import FastAPI, Depends,Header,HTTPException

app = FastAPI() 

# Basic Concept 

# can be to check user, auth , etc.  
# def common_logic():
#     return {
#         "message":"Common Logic Executed"
#     }

# @app.get("/home")
# def home(data=Depends(common_logic)):
#     return data

## User Example 

# def get_current_user():
#     return {
#         "user":"ashutosh"
#     }

# @app.get("/profile")
# def profile(user=Depends(get_current_user)):
#     return user 

# @app.get("/dashboard")
# def profile(user=Depends(get_current_user)):
#     return user 

## Auth example 
def verify_token(token:str=Header(None)):
    if token!="mysecrettoken":
        raise HTTPException(
            status_code=401,
            detail="Unauthorized"
        )
    return {
        "user":"Authorized User"
    }

@app.get("/secure-data")
def secure_data(user=Depends(verify_token)):
    return {
        "message":"secure data accessed",
        "user":user 
    }