from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "mysql+pymysql://root:password@localhost:3306/expense_sharing"
    APP_NAME: str = "Expense Sharing Service"
    DEBUG: bool = True

    class Config:
        env_file = ".env"


settings = Settings()
