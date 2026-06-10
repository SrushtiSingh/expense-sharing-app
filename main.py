from fastapi import FastAPI
from app.database import Base, engine
from app.routers import users, groups, expenses, balances, settlements

# Create all tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Expense Sharing Service",
    description="Track shared expenses and calculate balances between group members.",
    version="1.0.0"
)

# Register routers
app.include_router(users.router)
app.include_router(groups.router)
app.include_router(expenses.router)
app.include_router(balances.router)
app.include_router(settlements.router)


@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "message": "Expense Sharing Service is running"}
