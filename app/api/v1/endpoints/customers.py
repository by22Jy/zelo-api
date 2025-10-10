# app/api/v1/endpoints/customer.py

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from typing import List

from app.core.database import get_db
from app.dependencies.auth import get_current_active_admin_or_owner, get_current_professional
from app.models import Professional
from app.schemas.customer import (
    CustomerCreate,
    CustomerResponse,
    CustomerSimple,
    CustomerUpdate,
    CustomerWithRelationships
)
from app.services.customer_service import CustomerService
from app.core.exceptions import CustomerNotFoundException

router = APIRouter(prefix="/customers", tags=["Clientes"])


@router.post("/", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_customer(
    data: CustomerCreate,
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Cria um novo cliente no salão.
    
    - **name**: Nome completo do cliente
    - **phone**: Telefone/WhatsApp (será normalizado automaticamente)
    - **email**: Email opcional
    - **birth_date**: Data de nascimento opcional
    """
    customer = CustomerService.create_customer(
        db=db,
        data=data,
        salon_id=current_user.salon_id,
        created_by_professional_id=current_user.id
    )
    return customer


@router.get("/", response_model=List[CustomerSimple])
def get_customers(
    include_inactive: bool = False,
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Lista todos os clientes do salão.
    
    - **include_inactive**: Se True, inclui clientes desativados
    """
    customers = CustomerService.get_customers_by_salon(
        db=db,
        salon_id=current_user.salon_id,
        include_inactive=include_inactive
    )
    return customers


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(
    customer_id: int,
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Obtém detalhes de um cliente específico.
    """
    customer = CustomerService.get_customer_by_id_or_fail(
        db=db,
        customer_id=customer_id,
        salon_id=current_user.salon_id
    )
    return customer


@router.get("/{customer_id}/details", response_model=CustomerWithRelationships)
def get_customer_with_relationships(
    customer_id: int,
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Obtém detalhes completos do cliente incluindo relacionamentos (salão e profissional que criou).
    """
    customer = CustomerService.get_customer_by_id_or_fail(
        db=db,
        customer_id=customer_id,
        salon_id=current_user.salon_id
    )
    return customer


@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(
    customer_id: int,
    data: CustomerUpdate,
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
): 
    """
    Atualiza dados de um cliente.
    
    Todos os campos são opcionais. Envie apenas os campos que deseja atualizar.
    
    - **name**: Nome completo do cliente
    - **phone**: Telefone/WhatsApp (será normalizado automaticamente)
    - **email**: Email opcional
    - **birth_date**: Data de nascimento opcional
    - **is_active**: Status ativo/inativo
    """
    customer = CustomerService.update_customer(
        db=db,
        customer_id=customer_id,
        salon_id=current_user.salon_id,
        data=data
    )
    return customer


@router.patch("/{customer_id}/deactivate", response_model=CustomerResponse)
def deactivate_customer(
    customer_id: int,
    current_user: Professional = Depends(get_current_active_admin_or_owner),
    db: Session = Depends(get_db)
):
    """
    Desativa um cliente.
    
    Apenas OWNER ou ADMIN podem desativar clientes.
    """
    customer = CustomerService.deactivate_customer(
        db=db,
        customer_id=customer_id,
        salon_id=current_user.salon_id
    )
    return customer


@router.patch("/{customer_id}/reactivate", response_model=CustomerResponse)
def reactivate_customer(
    customer_id: int,
    current_user: Professional = Depends(get_current_active_admin_or_owner),
    db: Session = Depends(get_db)
):
    """
    Reativa um cliente desativado.
    
    Apenas OWNER ou ADMIN podem reativar clientes.
    """
    customer = CustomerService.reactivate_customer(
        db=db,
        customer_id=customer_id,
        salon_id=current_user.salon_id
    )
    return customer


@router.get("/phone/{phone}", response_model=CustomerResponse)
def get_customer_by_phone(
    phone: str,
    current_user: Professional = Depends(get_current_professional),
    db: Session = Depends(get_db)
):
    """
    Busca cliente por telefone no salão.
    
    Útil para verificar se um cliente já existe antes de criar novo cadastro.
    O telefone será normalizado automaticamente para o formato (XX) XXXXX-XXXX.
    """
    customer = CustomerService.get_customer_by_phone_and_salon(
        db=db,
        phone=phone,
        salon_id=current_user.salon_id
    )
    
    if not customer:
        raise CustomerNotFoundException()
    
    return customer