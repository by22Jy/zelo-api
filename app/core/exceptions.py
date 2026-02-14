# app/exceptions/custom_exceptions.py

"""
Exceções personalizadas para a API do Salão.

Todas as exceções herdam de HTTPException do FastAPI,
permitindo retornos HTTP padronizados e claros.
"""

from fastapi import HTTPException, status


# ============================================
# EXCEÇÃO BASE
# ============================================

class SalonAPIException(HTTPException):
    """
    Exceção base para todas as exceções da API.
    
    Todas as exceções personalizadas devem herdar desta classe.
    """
    def __init__(self, status_code: int, detail: str, headers: dict = None):
        super().__init__(status_code=status_code, detail=detail, headers=headers)


# ============================================
# EXCEÇÕES DE AUTENTICAÇÃO (401)
# ============================================

class InvalidCredentialsException(SalonAPIException):
    """
    Email ou senha incorretos.
    
    Usado em: Login
    Status: 401 UNAUTHORIZED
    """
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou senha incorretos"
        )


class InvalidTokenException(SalonAPIException):
    """
    Token JWT inválido ou expirado.
    
    Usado em: Rotas protegidas
    Status: 401 UNAUTHORIZED
    """
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado",
            headers={"WWW-Authenticate": "Bearer"}
        )


class IncompleteTokenException(SalonAPIException):
    """
    Token não contém os dados necessários (sub, salon_id, etc).
    
    Usado em: Validação de token
    Status: 401 UNAUTHORIZED
    """
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido: dados incompletos"
        )


# ============================================
# EXCEÇÕES DE PERMISSÃO (403)
# ============================================

class ProfessionalInactiveException(SalonAPIException):
    """
    Profissional está desativado no salão.
    
    Usado em: Validação de acesso
    Status: 403 FORBIDDEN
    """
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Sua conta neste salão está desativada. Entre em contato com o administrador."
        )


class SalonInactiveException(SalonAPIException):
    """
    Salão está temporariamente desativado.
    
    Usado em: Validação de acesso
    Status: 403 FORBIDDEN
    """
    def __init__(self, salon_name: str):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"O salão '{salon_name}' está temporariamente desativado. Entre em contato com o suporte."
        )


class WrongSalonAccessException(SalonAPIException):
    """
    Tentativa de acessar salão diferente do especificado no token.
    
    Usado em: Validação de acesso com múltiplos vínculos
    Status: 403 FORBIDDEN
    """
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Token inválido: você não tem permissão para acessar este salão."
        )


class NoActiveLinksException(SalonAPIException):
    """
    Profissional não possui vínculos ativos em nenhum salão.
    
    Usado em: Login
    Status: 403 FORBIDDEN
    """
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não possui vínculos ativos no momento"
        )


class InsufficientPermissionsException(SalonAPIException):
    """
    Profissional não tem permissão (role) para executar a ação.

    Usado em: Rotas que requerem OWNER, ADMIN, etc.
    Status: 403 FORBIDDEN
    """
    def __init__(self, required_role: str = None):
        if required_role:
            detail = f"Acesso negado. Apenas {required_role} pode acessar este recurso"
        else:
            detail = "Você não tem permissão para acessar este recurso"

        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail
        )


class PermissionDeniedException(SalonAPIException):
    """
    Permissão negada para executar a operação.

    Usado em: Validações de permissão em services (ex: intervalos customizados)
    Status: 403 FORBIDDEN
    """
    def __init__(self, message: str = "Você não tem permissão para executar esta operação"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=message
        )


# ============================================
# EXCEÇÕES DE RECURSO NÃO ENCONTRADO (404)
# ============================================

class ProfessionalNotFoundException(SalonAPIException):
    """
    Profissional não encontrado no banco de dados.
    
    Usado em: Busca de profissionais
    Status: 404 NOT FOUND
    """
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profissional não encontrado"
        )


class SalonNotFoundException(SalonAPIException):
    """
    Salão não encontrado no banco de dados.
    
    Usado em: Busca de salões
    Status: 404 NOT FOUND
    """
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Salão não encontrado"
        )


class LinkNotFoundException(SalonAPIException):
    """
    Vínculo entre profissional e salão não encontrado.
    
    Usado em: Login em salão específico
    Status: 404 NOT FOUND
    """
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vínculo não encontrado"
        )

class ServiceNotFoundException(SalonAPIException):
    """
    Serviço não encontrado no banco de dados.
    
    Usado em: Busca de serviços
    Status: 404 NOT FOUND
    """
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Serviço não encontrado"
        )


# ============================================
# EXCEÇÕES DE CONFLITO (409)
# ============================================

class EmailAlreadyExistsException(SalonAPIException):
    """
    Email já está cadastrado no sistema.
    
    Usado em: Registro (quando email é único globalmente)
    Status: 409 CONFLICT
    """
    def __init__(self, context: str = ""):
        detail = "Este email já está em uso"
        if context:
            detail += f" {context}"
        
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail
        )


class DuplicateLinkException(SalonAPIException):
    """
    Profissional já possui vínculo com este salão.

    Usado em: Tentativa de criar vínculo duplicado
    Status: 409 CONFLICT
    """
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail="Você já possui um vínculo com este salão"
        )


class ConflictException(SalonAPIException):
    """
    Conflito de dados detectado (sobreposição, duplicação, etc).

    Usado em: Validações de sobreposição de intervalos, conflitos com agendamentos
    Status: 409 CONFLICT
    """
    def __init__(self, message: str = "Conflito de dados detectado"):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=message
        )


# ============================================
# EXCEÇÕES DE REGRA DE NEGÓCIO (400)
# ============================================

class ActiveOwnerExistsException(SalonAPIException):
    """
    Profissional já é dono de outro salão ativo.

    Usado em: Tentativa de criar segundo salão como owner
    Status: 400 BAD REQUEST
    """
    def __init__(self, salon_name: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Este email já está cadastrado como dono do salão '{salon_name}'. Desative-o antes de criar um novo."
        )


class InvalidOperationException(SalonAPIException):
    """
    Operação inválida ou não permitida no contexto atual.
    
    Usado em: Regras de negócio específicas
    Status: 400 BAD REQUEST
    """
    def __init__(self, message: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )

# ============================================
# EXCEÇÕES DE WORK SCHEDULE
# ============================================

class WorkScheduleNotFoundException(BaseException):
    """
    Exceção lançada quando um horário de trabalho não é encontrado.
    
    Usage:
        raise WorkScheduleNotFoundException()
        raise WorkScheduleNotFoundException("Horário não encontrado para segunda-feira")
    """
    def __init__(self, message: str = "Horário de trabalho não encontrado"):
        self.message = message
        self.status_code = 404
        self.error_code = "WORK_SCHEDULE_NOT_FOUND"
        super().__init__(self.message)


class DuplicateScheduleException(SalonAPIException):
    """
    Exceção lançada quando tenta criar horário duplicado para o mesmo dia.

    Usage:
        raise DuplicateScheduleException()
        raise DuplicateScheduleException("Já existe horário para segunda-feira")
    """
    def __init__(self, message: str = "Já existe um horário cadastrado para este dia da semana"):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=message
        )


class InvalidScheduleTimeException(BaseException):
    """
    Exceção lançada quando os horários do schedule são inválidos.
    
    Exemplos:
    - Horário de fim antes do início
    - Intervalo fora do expediente
    - Intervalo de fim antes do início
    
    Usage:
        raise InvalidScheduleTimeException()
        raise InvalidScheduleTimeException("Horário de fim deve ser posterior ao início")
    """
    def __init__(self, message: str = "Horários inválidos no agendamento"):
        self.message = message
        self.status_code = 400  # Bad Request
        self.error_code = "INVALID_SCHEDULE_TIME"
        super().__init__(self.message)


class ScheduleConflictException(BaseException):
    """
    Exceção lançada quando há conflito de horários.
    
    Útil para quando implementar agendamentos de clientes
    e verificar se há conflito com horários já marcados.
    
    Usage:
        raise ScheduleConflictException()
        raise ScheduleConflictException("Já existe agendamento neste horário")
    """
    def __init__(self, message: str = "Conflito de horários detectado"):
        self.message = message
        self.status_code = 409  # Conflict
        self.error_code = "SCHEDULE_CONFLICT"
        super().__init__(self.message)


# ============================================
# EXCEÇÕES DE CUSTOMERS
# ============================================

class RateLimitExceededException(SalonAPIException):
    """
    Limite de requisições excedido.

    Usado em: Rate limiting
    Status: 429 TOO MANY REQUESTS
    """
    def __init__(self, detail: str = "Limite de requisições excedido. Tente novamente em instantes."):
        super().__init__(
            status_code=429,
            detail=detail
        )


class CustomerNotFoundException(SalonAPIException):
    """
    Cliente não encontrado no banco de dados.
    
    Usado em: Busca de clientes
    Status: 404 NOT FOUND
    """
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cliente não encontrado"
        )