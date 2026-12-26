from pydantic import BaseModel, EmailStr, Field, field_validator


class Register(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)

    @field_validator('name')
    @classmethod
    def clean_name(cls, value):
        if len(value.strip()) < 2:
            raise ValueError('Enter your full name.')
        return value.strip()


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class EmailRequest(BaseModel):
    email: EmailStr


class ResetRequest(BaseModel):
    token: str = Field(min_length=32, max_length=200)
    password: str = Field(min_length=10, max_length=128)


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=3000)

    @field_validator('question')
    @classmethod
    def clean_question(cls, value):
        if len(value.strip()) < 2:
            raise ValueError('Enter a question.')
        return value.strip()


class SettingsUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=128)
    new_password: str = Field(min_length=10, max_length=128)


class DeleteAccount(BaseModel):
    password: str = Field(max_length=128)
