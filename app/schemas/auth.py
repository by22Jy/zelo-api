# app/schemas/auth.py
"""
Schemas Pydantic para Autenticação.

Schemas específicos para registro, login e gerenciamento de tokens.
"""

from pydantic import BaseModel, Field, EmailStr, ConfigDict
from typing import Optional

# ====== REGISTRO ======

class RegisterRequest(BaseModel):
    """
    Schema para registrar novo salão + profissional OWNER.
    
    Usado quando alguém cria uma conta pela primeira vez.
    Cria transação atômica: Salon + Professional (OWNER).
    """
    # Dados do profissional
    email: EmailStr = Field(..., description="Email do profissional (será o login)")
    name: str = Field(..., min_length=2, max_length=255, description="Nome completo do profissional")
    password: str = Field(..., min_length=8, max_length=100, description="Senha do profissional (min 8 caracteres)")

    # Dados do salão
    salon_name: str = Field(..., min_length=2, max_length=255, description="Nome do salão")
    salon_address: Optional[str] = Field(None, max_length=255, description="Endereço do salão")
    salon_phone: str = Field(..., pattern=r'^\(\d{2}\) \d{4,5}-\d{4}$', description="Telefone do salão no formato (XX) XXXXX-XXXX")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "dono@salao.com",
                "password": "senha123456",
                "name": "João Silva",
                "salon_name": "Salão Beleza Total",
                "salon_address": "Rua das Flores, 123",
                "salon_phone": "(41) 99999-9999"
            }
        }
    )

class RegisterResponse(BaseModel):
    """
    Schema de resposta após registro bem-sucedido.
    
    Retorna token para login automático e dados criados.
    """
    access_token: str
    token_type: str = "bearer"
    professional_id: int
    salon_id: int
    message: str = "Conta criada com sucesso!"


# ====== LOGIN ======

class LoginRequest(BaseModel):
    """
    Schema para login.
    
    Usado para autenticar um profissional existente.
    """
    email: EmailStr = Field(..., description="Email do profissional")
    password: str = Field(..., description="Senha do profissional")

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "email": "dono@salao.com",
                "password": "senha123456"
            }
        }
    )

class LoginResponse(BaseModel):
    """
    Schema de resposta após login bem-sucedido.
    
    Retorna token JWT e dados do usuário.
    """
    access_token: str
    token_type: str = "bearer"
    user: dict # dados do profissional logado

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                "token_type": "bearer",
                "user": {
                    "id": 1,
                    "email": "dono@salao.com",
                    "name": "João Silva",
                    "role": "OWNER",
                    "salon_id": 1,
                    "salon_name": "Salão Beleza Total"
                }
            }
        }
    )

class MultipleSalonsResponse(BaseModel):
    """
    Schema quando profissional tem múltiplos vínculos.
    
    Retorna lista de salões para o usuário escolher.
    """
    multiple_salons: bool = True
    message: str = "Selecione o salão para continuar."
    salons: list[dict]  # Lista de salões

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "multiple_salons": True,
                "message": "Você trabalha em múltiplos salões. Escolha qual deseja acessar:",
                "salons": [
                    {
                        "professional_id": 1,
                        "salon_id": 1,
                        "salon_name": "Salão Beleza Total",
                        "role": "OWNER",
                        "address": "Rua X, 123"
                    },
                    {
                        "professional_id": 2,
                        "salon_id": 2,
                        "salon_name": "Studio Hair",
                        "role": "PROFESSIONAL",
                        "address": "Av Y, 456"
                    }
                ]
            }
        }
    )

class SelectSalonRequest(BaseModel):
    """
    Schema para selecionar salão específico.
    
    Usado quando profissional tem múltiplos vínculos e escolhe um.
    """
    email: EmailStr
    password: str
    professional_id: int = Field(..., description="ID do vínculo específico")

# ====== TOKENS ======

class TokenResponse(BaseModel):
    """
    Schema genérico de resposta com token.
    
    Usado em diversos endpoints que retornam apenas token.
    """
    access_token: str
    token_type: str = "bearer"

class TokenData(BaseModel):
    """
    Schema dos dados contidos no JWT.
    
    Usado internamente para validar e extrair informações (payload) do token.
    """
    sub: str  # professional_id
    email: str
    salon_id: int
    role: str

class RefreshTokenRequest(BaseModel):
    """
    Schema para solicitar refresh de token.
    
    Usado quando o token está expirando e queremos um novo.
    """
    refresh_token: str

# ====== RESET MINHA SENHA ======

class ForgotPasswordRequest(BaseModel):
    """
    Schema para solicitar reset de senha.
    
    Envia email com token para resetar senha.
    """
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    """
    Schema para resetar senha com token.
    
    Usado quando usuário clica no link do email.
    """
    token: str = Field(..., description="Token recebido por email")
    new_password: str = Field(
        ..., 
        min_length=8, 
        max_length=100,
        description="Nova senha"
    )

class ResetPasswordResponse(BaseModel):
    """
    Resposta após reset de senha bem-sucedido.
    """
    message: str = "Senha alterada com sucesso! Você já pode fazer login com a nova senha."

# ====== VERIFICAÇÃO DE EMAIL ======

class VerifyEmailResponse(BaseModel):
    """
    Schema para verificar email.
    
    Usado quando usuário clica no link de verificação.
    """
    token: str = Field(..., description="Token de verificação")

class ResendVerificationRequest(BaseModel):
    """Schema para reenviar email de verificação"""
    email: EmailStr