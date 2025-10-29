# ============================================
# app/services/appointment_service.py
# ============================================
"""
Service para operações de Agendamento (CRUD).

Responsabilidades:
- Criar agendamentos (público e privado)
- Buscar agendamentos (por ID, filtros)
- Atualizar agendamentos
- Cancelar agendamentos
- Validar regras de negócio
- Realizar snapshots de dados
"""

import logging
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func
from datetime import datetime, timedelta, timezone, date
from typing import Optional, Dict
from decimal import Decimal

from app.models import (
    Appointment,
    Customer,
    Service,
    Professional,
    AppointmentStatus,
    Salon
)
from app.schemas.appointment import (
    PublicAppointmentCreate,
    AppointmentCreate,
    AppointmentUpdate,
    AppointmentStatusUpdate,
    AppointmentCancel,
    AppointmentCheckIn,
    CustomerBookingInfo
)
from app.services.availability_service import AvailabilityService
from app.utils.time_slots import add_minutes_to_time
from app.core.exceptions import (
    ServiceNotFoundException,
    CustomerNotFoundException,
    ProfessionalNotFoundException,
    InvalidOperationException,
)
from app.core.validators import AppointmentValidators
from app.core.cache import cache

logger = logging.getLogger(__name__)

class AppointmentService:
    """
    Service para gerenciar agendamentos.
    
    Métodos principais:
    - create_public_appointment: Cliente cria via link público
    - create_appointment: Profissional cria internamente
    - get_appointment_by_id: Busca por ID
    - list_appointments: Lista com filtros
    - update_appointment: Atualiza dados
    - cancel_appointment: Cancela agendamento
    - complete_appointment: Marca como concluído
    """
    
    # ================================================
    # CRIAR AGENDAMENTO (PÚBLICO)
    # ================================================
    
    @staticmethod
    def create_public_appointment(
        db: Session,
        salon_id: int,
        data: PublicAppointmentCreate
    ) -> Appointment:
        """
        Cria agendamento via API pública (auto-agendamento).
        
        Fluxo:
        1. Validar serviço existe e está ativo
        2. Buscar ou criar cliente
        3. Validar disponibilidade (double-check)
        4. Determinar profissional (se necessário)
        5. Criar snapshot do serviço
        6. Salvar agendamento
        
        Args:
            db: Sessão do banco
            salon_id: ID do salão
            data: Dados do agendamento público
            
        Returns:
            Appointment criado
            
        Raises:
            ServiceNotFoundException: Se serviço não existe
            InvalidOperationException: Se validações falharem
        """
        
        logger.info(
            f"Creating public appointment: "
            f"salon_id={salon_id}, service_id={data.service_id}, "
            f"date={data.appointment_date}, time={data.appointment_time}"
        )

        try:

            # ================================================
            # 1. VALIDAR SERVIÇO
            # ================================================
            
            # Buscar salão e serviço
            salon = db.query(Salon).filter(Salon.id == salon_id).first()        
            service = db.query(Service).filter(
                Service.id == data.service_id,
                Service.salon_id == salon_id,
                Service.is_active
            ).first()
            
            if not service:
                raise ServiceNotFoundException()
            
            # ================================================
            # VALIDAÇÕES ADICIONAIS
            # ================================================
            
            # 1. Validar range de data
            AppointmentValidators.validate_appointment_date_range(
                appointment_date=data.appointment_date,
                salon_max_booking_days=salon.max_booking_days
            )
            
            # 2. Validar antecedência mínima (apenas se for hoje ou amanhã)
            if data.appointment_date <= date.today() + timedelta(days=1):
                AppointmentValidators.validate_minimum_advance_notice(
                    appointment_date=data.appointment_date,
                    appointment_time=data.appointment_time,
                    min_booking_minutes=salon.min_booking_hours * 60
                )
            
            # 3. Validar formato de telefone
            AppointmentValidators.validate_phone_format(data.customer.phone)

            # ================================================
            # 4. VALIDAR HORÁRIO DE TRABALHO
            # ================================================

            # Importar modelo WorkSchedule
            from app.models.work_schedule import WorkSchedule
            from app.utils.time_slots import time_range_overlaps

            # Obter dia da semana (0=segunda, 6=domingo)
            day_of_week = data.appointment_date.weekday()

            # Se professional_id foi especificado, validar horário dele
            # Senão, validar que existe PELO MENOS UM profissional disponível neste dia
            if data.professional_id:
                # Validar horário de trabalho do profissional específico
                work_schedule = db.query(WorkSchedule).filter(
                    WorkSchedule.professional_id == data.professional_id,
                    WorkSchedule.day_of_week == day_of_week,
                    WorkSchedule.is_available == True
                ).first()

                if not work_schedule:
                    raise InvalidOperationException(
                        "Profissional não trabalha neste dia da semana"
                    )

                # Validar se horário está dentro do expediente
                AppointmentValidators.validate_business_hours(
                    appointment_time=data.appointment_time,
                    start_time=work_schedule.start_time,
                    end_time=work_schedule.end_time,
                    service_duration_minutes=service.duration_minutes
                )

                # Validar se não está durante intervalo (break)
                if work_schedule.break_start and work_schedule.break_end:
                    end_time = add_minutes_to_time(
                        data.appointment_time,
                        service.duration_minutes
                    )

                    if time_range_overlaps(
                        data.appointment_time, end_time,
                        work_schedule.break_start, work_schedule.break_end
                    ):
                        raise InvalidOperationException(
                            "Horário conflita com intervalo de descanso do profissional"
                        )

            # ================================================
            # 2. BUSCAR OU CRIAR CLIENTE
            # ================================================
            
            customer = AppointmentService._get_or_create_customer(
                db=db,
                salon_id=salon_id,
                customer_data=data.customer
            )
            
            # ================================================
            # 3. VALIDAR DISPONIBILIDADE (DOUBLE-CHECK)
            # ================================================
            
            available, reason = AvailabilityService.check_slot_availability(
                db=db,
                salon_id=salon_id,
                service_id=data.service_id,
                professional_id=data.professional_id,
                appointment_date=data.appointment_date,
                appointment_time=data.appointment_time
            )
            
            if not available:
                raise InvalidOperationException(
                    f"Horário não está mais disponível. {reason}"
                )
            
            # ================================================
            # 4. DETERMINAR PROFISSIONAL
            # ================================================
            
            # Se professional_id foi informado, usar
            # Se não, buscar profissional disponível automaticamente
            if data.professional_id:
                professional_id = data.professional_id
                
                # Validar que profissional existe e pertence ao salão
                professional = db.query(Professional).filter(
                    Professional.id == data.professional_id,
                    Professional.salon_id == salon_id,
                    Professional.is_active
                ).first()
                
                if not professional:
                    raise ProfessionalNotFoundException()
            else:
                # Alocação automática
                professional = AvailabilityService.find_available_professional(
                    db=db,
                    salon_id=salon_id,
                    service_id=data.service_id,
                    appointment_date=data.appointment_date,
                    appointment_time=data.appointment_time
                )
                
                if not professional:
                    raise InvalidOperationException(
                        "Nenhum profissional disponível neste horário"
                    )
                
                professional_id = professional.id
            
            # ================================================
            # 5. CRIAR SNAPSHOT DO SERVIÇO
            # ================================================
            
            snapshot = AppointmentService._create_service_snapshot(service)
            
            # ================================================
            # 6. CALCULAR END_TIME
            # ================================================
            
            end_time = add_minutes_to_time(
                data.appointment_time,
                snapshot["duration_minutes"]
            )
            
            # ================================================
            # 7. CRIAR AGENDAMENTO
            # ================================================

            appointment = Appointment(
                salon_id=salon_id,
                customer_id=customer.id,
                service_id=service.id,
                professional_id=professional_id,
                appointment_date=data.appointment_date,
                appointment_time=data.appointment_time,
                end_time=end_time,
                duration_minutes=snapshot["duration_minutes"],
                price=snapshot["price"],
                status=AppointmentStatus.CONFIRMED,
                notes=data.notes
            )
            
            db.add(appointment)
            db.commit()
            db.refresh(appointment)
            
            # ================================================
            # INVALIDAR CACHE DE DISPONIBILIDADE
            # ================================================
            # Quando criar agendamento, disponibilidade muda
            # Limpar todos os caches de get_available_slots (usa hash MD5, então deletar por prefixo)

            cache.delete_by_prefix("availability:get_available_slots")

            logger.debug(
                f"Cache invalidated for date {data.appointment_date}, "
                f"professional {professional_id}"
            )

            return appointment

        except Exception as e:
            logger.error(
                f"✗ Failed to create appointment: {str(e)}",
                exc_info=True
            )
            raise
    
    # ================================================
    # CRIAR AGENDAMENTO (PRIVADO - GESTÃO)
    # ================================================
    
    @staticmethod
    def create_appointment(
        db: Session,
        salon_id: int,
        data: AppointmentCreate,
        created_by_professional_id: Optional[int] = None
    ) -> Appointment:
        """
        Cria agendamento via API privada (gestão interna).
        
        Usado por profissionais autenticados para agendar clientes.
        Permite mais flexibilidade que o público (ex: agendar no passado).
        
        Args:
            db: Sessão do banco
            salon_id: ID do salão (do token)
            data: Dados do agendamento
            created_by_professional_id: Quem está criando (para auditoria)
            
        Returns:
            Appointment criado
            
        Raises:
            ServiceNotFoundException: Se serviço não existe
            CustomerNotFoundException: Se cliente não existe
            InvalidOperationException: Se validações falharem
        """
        
        # ================================================
        # 1. VALIDAR SERVIÇO
        # ================================================
        
        service = db.query(Service).filter(
            Service.id == data.service_id,
            Service.salon_id == salon_id,
            Service.is_active
        ).first()
        
        if not service:
            raise ServiceNotFoundException()
        
        # ================================================
        # 2. VALIDAR CLIENTE
        # ================================================
        
        customer = db.query(Customer).filter(
            Customer.id == data.customer_id,
            Customer.salon_id == salon_id
        ).first()
        
        if not customer:
            raise CustomerNotFoundException()
        
        # ================================================
        # 3. VALIDAR PROFISSIONAL (SE INFORMADO)
        # ================================================
        
        if data.professional_id:
            professional = db.query(Professional).filter(
                Professional.id == data.professional_id,
                Professional.salon_id == salon_id,
                Professional.is_active
            ).first()
            
            if not professional:
                raise ProfessionalNotFoundException()
            
            professional_id = data.professional_id
        else:
            # Alocação automática
            professional = AvailabilityService.find_available_professional(
                db=db,
                salon_id=salon_id,
                service_id=data.service_id,
                appointment_date=data.appointment_date,
                appointment_time=data.appointment_time
            )
            
            if not professional:
                raise InvalidOperationException(
                    "Nenhum profissional disponível neste horário"
                )
            
            professional_id = professional.id
        
        # ================================================
        # 4. VALIDAR DISPONIBILIDADE (OPCIONAL PARA ADMIN)
        # ================================================
        # Admins podem querer agendar no passado (registro histórico)
        # Então não validamos tão rigorosamente
        
        # Mas ainda verificamos conflitos se for data futura
        if data.appointment_date >= date.today():
            available, reason = AvailabilityService.check_slot_availability(
                db=db,
                salon_id=salon_id,
                service_id=data.service_id,
                professional_id=professional_id,
                appointment_date=data.appointment_date,
                appointment_time=data.appointment_time
            )
            
            if not available:
                raise InvalidOperationException(
                    f"Horário não disponível. {reason}"
                )
        
        # ================================================
        # 5. CRIAR SNAPSHOT DO SERVIÇO
        # ================================================
        
        snapshot = AppointmentService._create_service_snapshot(service)
        
        # ================================================
        # 6. CALCULAR END_TIME
        # ================================================
        
        end_time = add_minutes_to_time(
            data.appointment_time,
            snapshot["duration_minutes"]
        )
        
        # ================================================
        # 7. CRIAR AGENDAMENTO
        # ================================================
        
        appointment = Appointment(
            salon_id=salon_id,
            customer_id=customer.id,
            service_id=service.id,
            professional_id=professional_id,
            appointment_date=data.appointment_date,
            appointment_time=data.appointment_time,
            end_time=end_time,
            duration_minutes=snapshot["duration_minutes"],
            price=snapshot["price"],
            status=AppointmentStatus.CONFIRMED,
            notes=data.notes
        )
        
        db.add(appointment)
        db.commit()
        db.refresh(appointment)
        
        return appointment
    
    # ================================================
    # BUSCAR AGENDAMENTOS
    # ================================================
    
    @staticmethod
    def get_appointment_by_id(
        db: Session,
        appointment_id: int,
        salon_id: int
    ) -> Optional[Appointment]:
        """
        Busca agendamento por ID.
        
        Args:
            db: Sessão do banco
            appointment_id: ID do agendamento
            salon_id: ID do salão (validação de acesso)
            
        Returns:
            Appointment ou None
        """
        return db.query(Appointment).options(
            joinedload(Appointment.customer),
            joinedload(Appointment.service),
            joinedload(Appointment.professional)
        ).filter(
            Appointment.id == appointment_id,
            Appointment.salon_id == salon_id
        ).first()
    
    @staticmethod
    def get_appointment_by_id_or_fail(
        db: Session,
        appointment_id: int,
        salon_id: int
    ) -> Appointment:
        """
        Busca agendamento por ID ou lança exceção.
        
        Raises:
            InvalidOperationException: Se não encontrado
        """
        appointment = AppointmentService.get_appointment_by_id(
            db, appointment_id, salon_id
        )
        
        if not appointment:
            raise InvalidOperationException("Agendamento não encontrado")
        
        return appointment
    
    @staticmethod
    def list_appointments(
        db: Session,
        salon_id: int,
        appointment_date: Optional[date] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        professional_id: Optional[int] = None,
        customer_id: Optional[int] = None,
        status: Optional[AppointmentStatus] = None,
        limit: int = 100,
        offset: int = 0
    ) -> Dict:
        """
        Lista agendamentos com filtros.
        
        Args:
            db: Sessão do banco
            salon_id: ID do salão
            appointment_date: Filtrar por data específica
            start_date: Data inicial (intervalo)
            end_date: Data final (intervalo)
            professional_id: Filtrar por profissional
            customer_id: Filtrar por cliente
            status: Filtrar por status
            limit: Limite de resultados
            offset: Offset para paginação
            
        Returns:
            Dict com total e lista de appointments
        """
        
        # Query base
        query = db.query(Appointment).options(
            joinedload(Appointment.customer),
            joinedload(Appointment.service),
            joinedload(Appointment.professional)
        ).filter(
            Appointment.salon_id == salon_id
        )
        
        # Aplicar filtros
        if appointment_date:
            query = query.filter(Appointment.appointment_date == appointment_date)
        
        if start_date:
            query = query.filter(Appointment.appointment_date >= start_date)
        
        if end_date:
            query = query.filter(Appointment.appointment_date <= end_date)
        
        if professional_id:
            query = query.filter(Appointment.professional_id == professional_id)
        
        if customer_id:
            query = query.filter(Appointment.customer_id == customer_id)
        
        if status:
            query = query.filter(Appointment.status == status)
        
        # Contar total
        total = query.count()
        
        # Ordenar e paginar
        appointments = query.order_by(
            Appointment.appointment_date.desc(),
            Appointment.appointment_time.desc()
        ).limit(limit).offset(offset).all()
        
        return {
            "total": total,
            "appointments": appointments
        }
    
    # ================================================
    # ATUALIZAR AGENDAMENTO
    # ================================================
    
    @staticmethod
    def update_appointment(
        db: Session,
        appointment_id: int,
        salon_id: int,
        data: AppointmentUpdate
    ) -> Appointment:
        """
        Atualiza dados de um agendamento.
        
        Permite alterar:
        - Data e horário (reagendar)
        - Profissional
        - Observações
        
        Args:
            db: Sessão do banco
            appointment_id: ID do agendamento
            salon_id: ID do salão (validação)
            data: Novos dados
            
        Returns:
            Appointment atualizado
            
        Raises:
            InvalidOperationException: Se não encontrado ou validação falhar
        """
        
        # Buscar agendamento
        appointment = AppointmentService.get_appointment_by_id_or_fail(
            db, appointment_id, salon_id
        )
        
        # Validar que agendamento pode ser atualizado
        if appointment.status in [AppointmentStatus.CANCELLED, AppointmentStatus.COMPLETED]:
            raise InvalidOperationException(
                f"Não é possível atualizar agendamento {appointment.status.value}"
            )
        
        # ================================================
        # ATUALIZAR CAMPOS
        # ================================================
        
        update_dict = data.model_dump(exclude_unset=True)
        
        # Se está mudando data/hora, validar disponibilidade
        if "appointment_date" in update_dict or "appointment_time" in update_dict:
            new_date = update_dict.get("appointment_date", appointment.appointment_date)
            new_time = update_dict.get("appointment_time", appointment.appointment_time)
            new_prof = update_dict.get("professional_id", appointment.professional_id)
            
            # Validar nova disponibilidade
            available, reason = AvailabilityService.check_slot_availability(
                db=db,
                salon_id=salon_id,
                service_id=appointment.service_id,
                professional_id=new_prof,
                appointment_date=new_date,
                appointment_time=new_time
            )
            
            if not available:
                raise InvalidOperationException(
                    f"Novo horário não disponível. {reason}"
                )
            
            # Recalcular end_time se mudou horário
            if "appointment_time" in update_dict:
                appointment.end_time = add_minutes_to_time(
                    new_time,
                    appointment.duration_minutes
                )
        
        # Aplicar atualizações
        for key, value in update_dict.items():
            if key != "end_time":  # end_time já foi calculado acima
                setattr(appointment, key, value)
        
        db.commit()
        db.refresh(appointment)
        
        return appointment
    
    # ================================================
    # CANCELAR AGENDAMENTO
    # ================================================
    
    @staticmethod
    def cancel_appointment(
        db: Session,
        appointment_id: int,
        salon_id: int,
        data: AppointmentCancel,
        cancelled_by_professional_id: Optional[int] = None
    ) -> Appointment:
        """
        Cancela um agendamento.
        
        Args:
            db: Sessão do banco
            appointment_id: ID do agendamento
            salon_id: ID do salão (validação)
            data: Dados do cancelamento (motivo)
            cancelled_by_professional_id: Quem cancelou (se foi o salão)
            
        Returns:
            Appointment cancelado
            
        Raises:
            InvalidOperationException: Se já cancelado/concluído
        """

        logger.info(
            f"Cancelling appointment: "
            f"id={appointment_id}, "
            f"cancelled_by={cancelled_by_professional_id or 'customer'}"
        )

        # Buscar agendamento
        appointment = AppointmentService.get_appointment_by_id_or_fail(
            db, appointment_id, salon_id
        )
        
        # Guardar data antes de cancelar
        appointment_date = appointment.appointment_date
        service_id = appointment.service_id

        # Validar que pode ser cancelado
        if appointment.status == AppointmentStatus.CANCELLED:
            raise InvalidOperationException("Agendamento já está cancelado")
        
        if appointment.status == AppointmentStatus.COMPLETED:
            raise InvalidOperationException(
                "Não é possível cancelar agendamento concluído"
            )

        # Atualizar status
        appointment.status = AppointmentStatus.CANCELLED
        appointment.cancellation_reason = data.cancellation_reason
        appointment.cancelled_at = datetime.now(timezone.utc)
        appointment.cancelled_by_professional_id = cancelled_by_professional_id
        
        db.commit()
        db.refresh(appointment)

        # Invalidar cache (horário ficou livre - usa hash MD5, então deletar por prefixo)
        cache.delete_by_prefix("availability:get_available_slots")        

        logger.info(
            f"✓ Appointment cancelled: "
            f"id={appointment_id}, reason='{data.cancellation_reason[:50]}...'"
        )
        return appointment
    
    # ================================================
    # ATUALIZAR STATUS
    # ================================================
    
    @staticmethod
    def update_status(
        db: Session,
        appointment_id: int,
        salon_id: int,
        data: AppointmentStatusUpdate
    ) -> Appointment:
        """
        Atualiza apenas o status do agendamento.
        
        Args:
            db: Sessão do banco
            appointment_id: ID do agendamento
            salon_id: ID do salão
            data: Novo status e observações
            
        Returns:
            Appointment atualizado
        """
        
        # Buscar agendamento
        appointment = AppointmentService.get_appointment_by_id_or_fail(
            db, appointment_id, salon_id
        )
        
        # Atualizar status
        appointment.status = data.status
        
        # Adicionar observação se fornecida
        if data.notes:
            if appointment.notes:
                appointment.notes += f"\n\n[{datetime.now().strftime('%Y-%m-%d %H:%M')}] {data.notes}"
            else:
                appointment.notes = data.notes
        
        db.commit()
        db.refresh(appointment)

        return appointment

    # ================================================
    # CHECK-IN DE AGENDAMENTO
    # ================================================

    @staticmethod
    def check_in_appointment(
        db: Session,
        appointment_id: int,
        salon_id: int,
        professional_id: int,
        notes: Optional[str] = None
    ) -> Appointment:
        """
        Faz check-in de um agendamento (confirma comparecimento).

        Valida que:
        - Agendamento existe e pertence ao salão
        - Status é CONFIRMED (não cancelado, no-show ou já concluído)
        - Profissional autenticado é o profissional do agendamento
        - Data/hora do agendamento já passou ou está próxima (margem de 15min)

        Args:
            db: Sessão do banco
            appointment_id: ID do agendamento
            salon_id: ID do salão (validação)
            professional_id: ID do profissional que está fazendo check-in
            notes: Observações opcionais sobre o check-in

        Returns:
            Appointment com status COMPLETED

        Raises:
            InvalidOperationException: Se não pode fazer check-in
        """

        logger.info(
            f"Check-in appointment: "
            f"id={appointment_id}, "
            f"professional_id={professional_id}"
        )

        # Buscar agendamento
        appointment = AppointmentService.get_appointment_by_id_or_fail(
            db, appointment_id, salon_id
        )

        # Validar que profissional autenticado é o profissional do agendamento
        if appointment.professional_id != professional_id:
            raise InvalidOperationException(
                "Você só pode fazer check-in dos seus próprios agendamentos"
            )

        # Validar status atual
        if appointment.status == AppointmentStatus.CANCELLED:
            raise InvalidOperationException(
                "Não é possível fazer check-in de agendamento cancelado"
            )

        if appointment.status == AppointmentStatus.NO_SHOW:
            raise InvalidOperationException(
                "Não é possível fazer check-in de agendamento marcado como falta"
            )

        if appointment.status == AppointmentStatus.COMPLETED:
            raise InvalidOperationException(
                "Check-in já foi realizado para este agendamento"
            )

        # Validar data/hora - não permite check-in de agendamentos muito futuros
        # Margem de 15 minutos antes do horário agendado
        now = datetime.now(timezone.utc)
        appointment_datetime = datetime.combine(
            appointment.appointment_date,
            appointment.appointment_time,
            tzinfo=timezone.utc
        )

        # Permite check-in 15 minutos antes do horário agendado
        earliest_checkin = appointment_datetime - timedelta(minutes=15)

        if now < earliest_checkin:
            raise InvalidOperationException(
                f"Check-in só pode ser feito a partir de "
                f"{earliest_checkin.strftime('%H:%M')} (15 minutos antes do horário agendado)"
            )

        # Atualizar status para COMPLETED
        appointment.status = AppointmentStatus.COMPLETED
        appointment.checked_in_at = now
        appointment.checked_in_by_professional_id = professional_id

        # Adicionar observação se fornecida
        if notes:
            if appointment.notes:
                appointment.notes += f"\n\n[Check-in {now.strftime('%Y-%m-%d %H:%M')}] {notes}"
            else:
                appointment.notes = notes

        db.commit()
        db.refresh(appointment)

        logger.info(
            f"✓ Check-in completed: "
            f"id={appointment_id}, "
            f"professional_id={professional_id}"
        )

        return appointment

    @staticmethod
    def register_no_show(
        db: Session,
        appointment_id: int,
        salon_id: int,
        professional_id: int,
        professional_role: str,
        notes: Optional[str] = None
    ) -> Appointment:
        """
        Registra não comparecimento (no-show) de um agendamento.

        Valida que:
        - Agendamento existe e pertence ao salão
        - Status é CONFIRMED (não cancelado, no-show ou já concluído)
        - Profissional autenticado é o profissional do agendamento OU
          é ADMIN/OWNER (podem marcar qualquer agendamento)
        - Sem validação de tempo (pode registrar a qualquer momento)

        Args:
            db: Sessão do banco
            appointment_id: ID do agendamento
            salon_id: ID do salão (validação)
            professional_id: ID do profissional que está registrando
            professional_role: Role do profissional (PROFESSIONAL, ADMIN, OWNER)
            notes: Observações opcionais sobre o não comparecimento

        Returns:
            Appointment com status NO_SHOW

        Raises:
            InvalidOperationException: Se não pode registrar no-show
        """

        logger.info(
            f"Registering no-show: "
            f"id={appointment_id}, "
            f"professional_id={professional_id}, "
            f"role={professional_role}"
        )

        # Buscar agendamento
        appointment = AppointmentService.get_appointment_by_id_or_fail(
            db, appointment_id, salon_id
        )

        # Validar permissões:
        # - PROFESSIONAL: só pode marcar seus próprios agendamentos
        # - ADMIN/OWNER: podem marcar qualquer agendamento
        if professional_role == "PROFESSIONAL":
            if appointment.professional_id != professional_id:
                raise InvalidOperationException(
                    "Você só pode registrar no-show dos seus próprios agendamentos"
                )
        # ADMIN e OWNER podem marcar qualquer agendamento (sem validação adicional)

        # Validar status atual
        if appointment.status == AppointmentStatus.CANCELLED:
            raise InvalidOperationException(
                "Não é possível registrar no-show de agendamento cancelado"
            )

        if appointment.status == AppointmentStatus.NO_SHOW:
            raise InvalidOperationException(
                "Este agendamento já está marcado como não comparecimento"
            )

        if appointment.status == AppointmentStatus.COMPLETED:
            raise InvalidOperationException(
                "Não é possível registrar no-show de agendamento já concluído"
            )

        # Sem validação de tempo - pode registrar a qualquer momento

        # Atualizar status para NO_SHOW
        now = datetime.now(timezone.utc)
        appointment.status = AppointmentStatus.NO_SHOW
        appointment.no_show_registered_at = now
        appointment.no_show_registered_by_professional_id = professional_id

        # Adicionar observação se fornecida
        if notes:
            if appointment.notes:
                appointment.notes += f"\n\n[No-show {now.strftime('%Y-%m-%d %H:%M')}] {notes}"
            else:
                appointment.notes = notes

        db.commit()
        db.refresh(appointment)

        logger.info(
            f"✓ No-show registered: "
            f"id={appointment_id}, "
            f"professional_id={professional_id}"
        )

        return appointment

    # ================================================
    # MÉTODOS AUXILIARES PRIVADOS
    # ================================================
    
    @staticmethod
    def _get_or_create_customer(
        db: Session,
        salon_id: int,
        customer_data: CustomerBookingInfo
    ) -> Customer:
        """
        Busca cliente existente ou cria novo.
        
        Busca por telefone + salon_id (unique constraint).
        Se não existe, cria novo cliente.
        
        Args:
            db: Sessão do banco
            salon_id: ID do salão
            customer_data: Dados do cliente
            
        Returns:
            Customer (existente ou novo)
        """
        
        # Buscar cliente existente por telefone
        customer = db.query(Customer).filter(
            Customer.phone == customer_data.phone,
            Customer.salon_id == salon_id
        ).first()
        
        if customer:
            # Cliente já existe
            # Atualizar dados se mudaram (opcional)
            if customer.name != customer_data.name:
                customer.name = customer_data.name
            
            if customer_data.email and customer.email != customer_data.email:
                customer.email = customer_data.email
            
            db.commit()
            db.refresh(customer)
        else:
            # Criar novo cliente (auto-cadastro)
            customer = Customer(
                salon_id=salon_id,
                name=customer_data.name,
                phone=customer_data.phone,
                email=customer_data.email,
                created_by_professional_id=None  # Auto-cadastro
            )
            
            db.add(customer)
            db.commit()
            db.refresh(customer)
        
        return customer
    
    @staticmethod
    def _create_service_snapshot(service: Service) -> Dict:
        """
        Cria snapshot dos dados do serviço.
        
        Copia valores atuais para preservar histórico.
        
        Args:
            service: Objeto Service
            
        Returns:
            Dict com price e duration_minutes
        """
        return {
            "price": service.price,
            "duration_minutes": service.duration_minutes
        }
    
    # ================================================
    # MÉTODOS AUXILIARES - ESTATÍSTICAS (FUTURO)
    # ================================================
    
    @staticmethod
    def get_appointment_stats(
        db: Session,
        salon_id: int,
        start_date: date,
        end_date: date
    ) -> Dict:
        """
        Calcula estatísticas de agendamentos.
        
        Útil para dashboard e relatórios.
        
        Args:
            db: Sessão do banco
            salon_id: ID do salão
            start_date: Data inicial
            end_date: Data final
            
        Returns:
            Dict com estatísticas
        """
        
        # Total de agendamentos
        total = db.query(func.count(Appointment.id)).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date)
        ).scalar()
        
        # Agendamentos por status
        by_status = db.query(
            Appointment.status,
            func.count(Appointment.id)
        ).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date)
        ).group_by(Appointment.status).all()
        
        # Receita total (apenas COMPLETED)
        revenue = db.query(func.sum(Appointment.price)).filter(
            Appointment.salon_id == salon_id,
            Appointment.appointment_date.between(start_date, end_date),
            Appointment.status == AppointmentStatus.COMPLETED
        ).scalar() or Decimal("0.00")
        
        return {
            "total": total,
            "by_status": {status.value: count for status, count in by_status},
            "revenue": revenue
        }