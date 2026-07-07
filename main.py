from fastapi import FastAPI,Request
import time 

app=FastAPI()

## have to make this asyncware
## Middlware -> check auth(jwt),security check,remove/add to req headers, rate limit, logging 
## to run common logic 
# @app.middleware("http")
# async def my_middleware(request:Request,call_next):
#     print("Request Received")

#     response=await call_next(request)

#     print("Response sent")

#     return response 

@app.middleware("http")
async def log_middleware(request:Request,call_next):
    start_time=time.time()

    response=await call_next(request)

    process_time=time.time()-start_time

    print(f"Path:{request.url.path} | Time : {process_time}")

    return response

