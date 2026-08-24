from pydantic import BaseModel


class CreateUserDTO(BaseModel):
    username: str
    password: str
    nombre:   str = ""
    rol:      str = "operador"


class UpdateRoleDTO(BaseModel):
    rol: str


class ResetPasswordDTO(BaseModel):
    new_password: str
