from fastapi import FastAPI 
from pydantic import BaseModel 

app=FastAPI()

## Todo list to store todos 
todos=[]

## Todo Pydantic Model 
class Todo(BaseModel):
    id:int 
    title:str 
    completed:bool


## CRUD routes

## Create Todo 
@app.post("/todos")
def create_todo(todo:Todo):
    todos.append(todo)
    return {
        "message":"todo created successfully",
        "data":todo 
    }

## Read Todo 
@app.get("/todos")
def get_todos():
    return todos

## Read todo by id 
@app.get("/todos/{todo_id}")
def get_todo(todo_id:int):
        todo=list(filter(lambda x:x.id==todo_id,todos))
        return todo


## Update todo 
@app.put("/todos/{todo_id}")
def update_todo(todo_id:int,updated_todo:Todo):
     for index,todo in enumerate(todos):
          if todo.id==todo_id:
               todos[index]=updated_todo
               return {
                     "message":"Data Updated",
                     "data": updated_todo
                }
     return {"error":"Todo not found"}

## Delete todo 
@app.delete("/todos/{todo_id}")
def delete_todo(todo_id:int):
     for index,todo in enumerate(todos):
          if todo.id==todo_id:
               todos.pop(index)
               return {
                    "message": "data removed successfully"
               }
     return {
          "error":"Todo not found"
     }