# ============================================
# app/services/availability_service.py
# ============================================
"""
Service para cálculo de disponibilidade de horários.

Este é o serviço mais complexo do módulo de agendamentos.
Responsável por calcular quais horários estão disponíveis
para agendamento considerando múltiplos fatores.

Algoritmo em Camadas:
1. Determinar profissionais elegíveis
2. Filtrar por work schedule
3. Gerar slots base
4. Remover slots no break
5. Remover slots ocupados
6. Validar antecedência mínima
"""

import logging
from sqlalchemy.orm import Session
from datetime import date, time, datetime, timedelta, timezone
from typing import List, Optional, Tuple, Dict

from app.core.cache import cached
from app.core.config import settings
from app.models import (
    Professional,
    Service,
    Appointment,
    WorkSchedule,
    Salon,
    ProfessionalService,
    AppointmentStatus
)
from app.schemas.appointment import TimeSlot, AvailabilityResponse
from app.utils.time_slots import (
    get_time_slots_between,
    is_slot_available,
    add_minutes_to_time
)
from app.core.exceptions import (
    ServiceNotFoundException,
    ProfessionalNotFoundException,
    InvalidOperationException
)
from app.services.professional_break_service import ProfessionalBreakService

logger = logging.getLogger(__name__)

class AvailabilityService:
    """
    Service para calcular disponibilidade de horários.
    
    Métodos principais:
    - get_available_slots: Calcula slots disponíveis
    - check_slot_availability: Verifica se slot específico está livre
    """
    
    @staticmethod
    @cached(ttl_seconds=300, key_prefix="availability") # Cached por 5 minutos
    def get_available_slots(
        db: Session,
        salon_id: int,
        service_id: int,
        target_date: date,
        professional_id: Optional[int] = None,
        interval_minutes: int = 15
    ) -> AvailabilityResponse:
        """
        Calcula horários disponíveis para agendamento.
        
        Este é o método principal do AvailabilityService.
        Implementa o algoritmo de disponibilidade em camadas.

        Cache disponível por 5 minutos.
        
        Args:
            db: Sessão do banco de dados
            salon_id: ID do salão
            service_id: ID do serviço desejado
            target_date: Data para verificar disponibilidade
            professional_id: ID do profissional (None = qualquer um)
            interval_minutes: Intervalo entre slots (padrão: 15min)
            
        Returns:
            AvailabilityResponse com lista de slots disponíveis
            
        Raises:
            ServiceNotFoundException: Se serviço não existe
            InvalidOperationException: Se data inválida ou sem profissionais
        """

        logger.debug(
            f"Calculating availability (may hit cache): "
            f"salon={salon_id}, service={service_id}, "
            f"date={target_date}, professional={professional_id}"
        )        
        
        # ================================================
        # VALIDAÇÕES INICIAIS
        # ================================================
        
        # Validar data não está no passado
        if target_date < date.today():
            raise InvalidOperationException("Data não pode ser no passado")
        
        # Buscar serviço
        service = db.query(Service).filter(
            Service.id == service_id,
            Service.salon_id == salon_id,
            Service.is_active
        ).first()
        
        if not service:
            raise ServiceNotFoundException()
        
        # Buscar salão (para configs)
        salon = db.query(Salon).filter(Salon.id == salon_id).first()
        
        # ================================================
        # CAMADA 1: DETERMINAR PROFISSIONAIS ELEGÍVEIS
        # ================================================
        
        if professional_id:
            # Profissional específico informado
            professionals = AvailabilityService._get_specific_professional(
                db, professional_id, service_id
            )
        else:
            # Buscar todos profissionais que prestam o serviço
            professionals = AvailabilityService._get_professionals_for_service(
                db, salon_id, service_id
            )
        
        if not professionals:
            raise InvalidOperationException(
                "Nenhum profissional disponível para este serviço"
            )
        
        # ================================================
        # CAMADA 2-6: CALCULAR SLOTS PARA CADA PROFISSIONAL
        # ================================================
        
        all_slots = []
        
        for professional in professionals:
            prof_slots = AvailabilityService._calculate_slots_for_professional(
                db=db,
                professional=professional,
                service=service,
                target_date=target_date,
                interval_minutes=interval_minutes,
                salon=salon
            )
            
            all_slots.extend(prof_slots)
        
        # ================================================
        # PÓS-PROCESSAMENTO
        # ================================================
        
        # Se múltiplos profissionais, remover duplicatas (mesmo horário)
        if not professional_id and len(professionals) > 1:
            all_slots = AvailabilityService._deduplicate_slots(all_slots)
        
        # Ordenar por horário
        all_slots.sort(key=lambda x: x["time"])
        
        # Converter para TimeSlot schemas
        time_slots = [
            TimeSlot(time=slot["time"], end_time=slot["end_time"])
            for slot in all_slots
        ]

        result = AvailabilityResponse(
            date=target_date,
            service_id=service_id,
            professional_id=professional_id,
            available_slots=time_slots
        )

        logger.info(
            f"Availability calculated: "
            f"{len(result.available_slots)} slots found"
        )        
        
        return result
    
    # ================================================
    # MÉTODOS AUXILIARES - CAMADA 1
    # ================================================
    
    @staticmethod
    def _get_specific_professional(
        db: Session,
        professional_id: int,
        service_id: int
    ) -> List[Professional]:
        """
        Busca profissional específico e valida se presta o serviço.
        """
        professional = db.query(Professional).filter(
            Professional.id == professional_id,
            Professional.is_active
        ).first()
        
        if not professional:
            raise ProfessionalNotFoundException()
        
        # Verificar se profissional presta o serviço
        can_provide = db.query(ProfessionalService).filter(
            ProfessionalService.professional_id == professional_id,
            ProfessionalService.service_id == service_id
        ).first()
        
        if not can_provide:
            raise InvalidOperationException(
                "Este profissional não realiza este serviço"
            )
        
        return [professional]
    
    @staticmethod
    def _get_professionals_for_service(
        db: Session,
        salon_id: int,
        service_id: int
    ) -> List[Professional]:
        """
        Busca todos profissionais que prestam um serviço.
        """
        professionals = db.query(Professional).join(
            ProfessionalService,
            ProfessionalService.professional_id == Professional.id
        ).filter(
            Professional.salon_id == salon_id,
            Professional.is_active,
            ProfessionalService.service_id == service_id
        ).all()
        
        return professionals
    
    # ================================================
    # MÉTODOS AUXILIARES - CAMADAS 2-6
    # ================================================
    
    @staticmethod
    def _calculate_slots_for_professional(
        db: Session,
        professional: Professional,
        service: Service,
        target_date: date,
        interval_minutes: int,
        salon: Salon
    ) -> List[Dict]:
        """
        Calcula slots disponíveis para um profissional específico.
        
        Implementa camadas 2-6 do algoritmo.
        """
        
        # ================================================
        # CAMADA 2: BUSCAR WORK SCHEDULE
        # ================================================
        
        day_of_week = target_date.weekday()  # 0=segunda, 6=domingo
        
        work_schedule = db.query(WorkSchedule).filter(
            WorkSchedule.professional_id == professional.id,
            WorkSchedule.day_of_week == day_of_week,
            WorkSchedule.is_available
        ).first()
        
        # Se não tem schedule para este dia, retorna vazio
        if not work_schedule:
            return []
        
        # ================================================
        # CAMADA 3: GERAR SLOTS BASE
        # ================================================
        
        candidate_slots = get_time_slots_between(
            start_time=work_schedule.start_time,
            end_time=work_schedule.end_time,
            slot_duration_minutes=service.duration_minutes,
            interval_minutes=interval_minutes
        )
        
        # ================================================
        # CAMADA 4: BUSCAR AGENDAMENTOS EXISTENTES
        # ================================================
        
        existing_appointments = db.query(Appointment).filter(
            Appointment.professional_id == professional.id,
            Appointment.appointment_date == target_date,
            Appointment.status.in_([
                AppointmentStatus.CONFIRMED,
                AppointmentStatus.COMPLETED  # Incluir completed caso seja hoje
            ])
        ).all()
        
        # Converter para lista de tuplas (start_time, end_time)
        occupied_ranges = [
            (appt.appointment_time, appt.end_time)
            for appt in existing_appointments
        ]
        
        # ================================================
        # CAMADA 4.5: BUSCAR BREAKS CUSTOMIZADOS
        # ================================================

        # Buscar breaks customizados se feature flag habilitada E salão permite
        if settings.USE_CUSTOM_BREAKS and salon.allow_custom_breaks:
            professional_breaks = ProfessionalBreakService.get_active_breaks_for_date(
                db=db,
                professional_id=professional.id,
                target_date=target_date
            )

            # Converter para break_ranges
            break_ranges = [
                (brk.start_time, brk.end_time)
                for brk in professional_breaks
            ]

            logger.info(
                "Using custom breaks for availability calculation",
                extra={
                    "event": "custom_breaks_usage",
                    "professional_id": professional.id,
                    "salon_id": salon.id,
                    "target_date": str(target_date),
                    "breaks_count": len(professional_breaks),
                    "system": "custom_breaks"
                }
            )
        else:
            # Feature desabilitada ou salão não permite: usar lista vazia
            break_ranges = []

            # Log informando qual o motivo de não usar custom breaks
            if not settings.USE_CUSTOM_BREAKS:
                logger.warning(
                    "Custom breaks feature is DISABLED globally",
                    extra={
                        "event": "custom_breaks_disabled",
                        "salon_id": salon.id,
                        "professional_id": professional.id,
                        "feature_flag": "USE_CUSTOM_BREAKS",
                        "system": "legacy"
                    }
                )
            elif not salon.allow_custom_breaks:
                logger.info(
                    "Salon does not allow custom breaks, using legacy system",
                    extra={
                        "event": "custom_breaks_disabled_salon",
                        "salon_id": salon.id,
                        "salon_name": salon.name,
                        "professional_id": professional.id,
                        "system": "legacy"
                    }
                )

        # Breaks agora vêm exclusivamente de ProfessionalBreak
        # Não há fallback para WorkSchedule.break_start/break_end

        # ================================================
        # CAMADA 5: FILTRAR SLOTS DISPONÍVEIS
        # ================================================

        available_slots = []

        for slot_start, slot_end in candidate_slots:
            # Verificar se slot está disponível considerando:
            # - Breaks customizados do profissional (ou break padrão)
            # - Agendamentos existentes
            if is_slot_available(
                slot_start=slot_start,
                slot_end=slot_end,
                break_ranges=break_ranges,
                occupied_ranges=occupied_ranges
            ):
                available_slots.append({
                    "time": slot_start.strftime("%H:%M"),
                    "end_time": slot_end.strftime("%H:%M"),
                    "professional_id": professional.id,
                    "slot_start_obj": slot_start,  # Para ordenação
                })
        
        # ================================================
        # CAMADA 6: VALIDAR ANTECEDÊNCIA MÍNIMA
        # ================================================
        
        if target_date == date.today():
            available_slots = AvailabilityService._filter_by_min_advance(
                slots=available_slots,
                min_booking_minutes=salon.min_booking_minutes,
                target_date=target_date
            )
        
        return available_slots
    
    @staticmethod
    def _filter_by_min_advance(
        slots: List[Dict],
        min_booking_minutes: int,
        target_date: date
    ) -> List[Dict]:
        """
        Remove slots que não atendem antecedência mínima.
        
        Aplica apenas se target_date == hoje.
        """
        now = datetime.now(timezone.utc)
        min_datetime = now + timedelta(minutes=min_booking_minutes)
        
        filtered_slots = []
        
        for slot in slots:
            slot_datetime = datetime.combine(
                target_date,
                slot["slot_start_obj"]
            )
            
            # Adicionar timezone awareness
            slot_datetime = slot_datetime.replace(tzinfo=timezone.utc)
            
            if slot_datetime >= min_datetime:
                filtered_slots.append(slot)
        
        return filtered_slots
    
    @staticmethod
    def _deduplicate_slots(slots: List[Dict]) -> List[Dict]:
        """
        Remove slots duplicados (mesmo horário de múltiplos profissionais).
        
        Mantém apenas um slot por horário quando há múltiplos profissionais.
        Usado quando salão não permite escolha de profissional.
        """
        seen_times = set()
        unique_slots = []
        
        for slot in slots:
            time_key = slot["time"]
            
            if time_key not in seen_times:
                seen_times.add(time_key)
                # Remover professional_id para não expor na resposta
                unique_slot = {
                    "time": slot["time"],
                    "end_time": slot["end_time"],
                    "slot_start_obj": slot["slot_start_obj"]
                }
                unique_slots.append(unique_slot)
        
        return unique_slots
    
    # ================================================
    # MÉTODOS AUXILIARES - VALIDAÇÃO DE SLOT ESPECÍFICO
    # ================================================
    
    @staticmethod
    def check_slot_availability(
        db: Session,
        salon_id: int,
        service_id: int,
        professional_id: Optional[int],
        appointment_date: date,
        appointment_time: time
    ) -> Tuple[bool, Optional[str]]:
        """
        Verifica se um slot específico está disponível.
        
        Útil para validar antes de criar agendamento (double-check).
        
        Args:
            db: Sessão do banco
            salon_id: ID do salão
            service_id: ID do serviço
            professional_id: ID do profissional (None = buscar qualquer um)
            appointment_date: Data do agendamento
            appointment_time: Horário do agendamento
            
        Returns:
            Tupla (disponível: bool, motivo: Optional[str])
            
        Examples:
            >>> available, reason = check_slot_availability(...)
            >>> if not available:
            ...     print(f"Slot indisponível: {reason}")
        """
        
        # Buscar serviço e salão
        service = db.query(Service).filter(
            Service.id == service_id,
            Service.salon_id == salon_id
        ).first()

        if not service:
            return False, "Serviço não encontrado"

        # Buscar salão para verificar feature flag
        salon = db.query(Salon).filter(Salon.id == salon_id).first()
        if not salon:
            return False, "Salão não encontrado"
        
        # Calcular end_time
        slot_end = add_minutes_to_time(appointment_time, service.duration_minutes)
        
        # Determinar profissional
        if professional_id:
            professional = db.query(Professional).filter(
                Professional.id == professional_id
            ).first()
            
            if not professional:
                return False, "Profissional não encontrado"
            
            professionals_to_check = [professional]
        else:
            # Buscar qualquer profissional disponível
            professionals_to_check = AvailabilityService._get_professionals_for_service(
                db, salon_id, service_id
            )
            
            if not professionals_to_check:
                return False, "Nenhum profissional disponível"
        
        # Verificar cada profissional
        for prof in professionals_to_check:
            # Buscar work schedule
            day_of_week = appointment_date.weekday()
            work_schedule = db.query(WorkSchedule).filter(
                WorkSchedule.professional_id == prof.id,
                WorkSchedule.day_of_week == day_of_week,
                WorkSchedule.is_available
            ).first()
            
            if not work_schedule:
                continue
            
            # Verificar se está dentro do horário de trabalho
            if not (work_schedule.start_time <= appointment_time and 
                    slot_end <= work_schedule.end_time):
                continue
            
            # Buscar agendamentos existentes
            existing = db.query(Appointment).filter(
                Appointment.professional_id == prof.id,
                Appointment.appointment_date == appointment_date,
                Appointment.status.in_([
                    AppointmentStatus.CONFIRMED,
                    AppointmentStatus.COMPLETED
                ])
            ).all()
            
            occupied_ranges = [
                (appt.appointment_time, appt.end_time)
                for appt in existing
            ]

            # Buscar breaks customizados se feature flag habilitada E salão permite
            if settings.USE_CUSTOM_BREAKS and salon.allow_custom_breaks:
                professional_breaks = ProfessionalBreakService.get_active_breaks_for_date(
                    db=db,
                    professional_id=prof.id,
                    target_date=appointment_date
                )

                # Converter para break_ranges
                break_ranges = [
                    (brk.start_time, brk.end_time)
                    for brk in professional_breaks
                ]

                logger.info(
                    "Using custom breaks for slot availability check",
                    extra={
                        "event": "custom_breaks_usage",
                        "professional_id": prof.id,
                        "salon_id": salon.id,
                        "target_date": str(appointment_date),
                        "breaks_count": len(professional_breaks),
                        "system": "custom_breaks",
                        "context": "check_slot_availability"
                    }
                )
            else:
                # Feature desabilitada ou salão não permite: usar lista vazia
                break_ranges = []

                # Log informando qual o motivo de não usar custom breaks
                if not settings.USE_CUSTOM_BREAKS:
                    logger.debug(
                        "Custom breaks feature is DISABLED globally (check_slot_availability)",
                        extra={
                            "event": "custom_breaks_disabled",
                            "salon_id": salon.id,
                            "professional_id": prof.id,
                            "system": "legacy",
                            "context": "check_slot_availability"
                        }
                    )
                elif not salon.allow_custom_breaks:
                    logger.debug(
                        "Salon does not allow custom breaks (check_slot_availability)",
                        extra={
                            "event": "custom_breaks_disabled_salon",
                            "salon_id": salon.id,
                            "professional_id": prof.id,
                            "system": "legacy",
                            "context": "check_slot_availability"
                        }
                    )

            # Breaks agora vêm exclusivamente de ProfessionalBreak
            # Não há fallback para WorkSchedule.break_start/break_end

            if False:  # Legacy code removed
                logger.debug(
                    "Legacy WorkSchedule break code removed",
                    extra={
                        "event": "custom_breaks_fallback",
                        "professional_id": prof.id,
                        "salon_id": salon.id,
                        "target_date": str(appointment_date),
                        "system": "legacy_fallback",
                        "context": "check_slot_availability"
                    }
                )

            # Verificar disponibilidade
            if is_slot_available(
                slot_start=appointment_time,
                slot_end=slot_end,
                break_ranges=break_ranges,
                occupied_ranges=occupied_ranges
            ):
                # Encontrou profissional disponível!
                return True, None
        
        # Nenhum profissional disponível neste horário
        return False, "Horário não disponível"
    
    @staticmethod
    def find_available_professional(
        db: Session,
        salon_id: int,
        service_id: int,
        appointment_date: date,
        appointment_time: time
    ) -> Optional[Professional]:
        """
        Encontra um profissional disponível para determinado slot.
        
        Usado quando salão não permite escolha de profissional.
        
        Args:
            db: Sessão do banco
            salon_id: ID do salão
            service_id: ID do serviço
            appointment_date: Data do agendamento
            appointment_time: Horário do agendamento
            
        Returns:
            Professional disponível ou None
        """
        
        # Buscar serviço e salão
        service = db.query(Service).filter(
            Service.id == service_id,
            Service.salon_id == salon_id
        ).first()

        if not service:
            return None

        salon = db.query(Salon).filter(Salon.id == salon_id).first()
        if not salon:
            return None

        # Calcular end_time
        slot_end = add_minutes_to_time(appointment_time, service.duration_minutes)

        # Buscar profissionais que prestam o serviço
        professionals = AvailabilityService._get_professionals_for_service(
            db, salon_id, service_id
        )

        # Tentar cada profissional
        for prof in professionals:
            available, _ = AvailabilityService._is_professional_available(
                db=db,
                professional=prof,
                salon=salon,
                appointment_date=appointment_date,
                slot_start=appointment_time,
                slot_end=slot_end
            )
            
            if available:
                return prof
        
        return None
    
    @staticmethod
    def _is_professional_available(
        db: Session,
        professional: Professional,
        salon: Salon,
        appointment_date: date,
        slot_start: time,
        slot_end: time
    ) -> Tuple[bool, Optional[str]]:
        """
        Verifica se profissional está disponível em determinado slot.

        Helper interno usado por find_available_professional.
        """
        
        # Buscar work schedule
        day_of_week = appointment_date.weekday()
        work_schedule = db.query(WorkSchedule).filter(
            WorkSchedule.professional_id == professional.id,
            WorkSchedule.day_of_week == day_of_week,
            WorkSchedule.is_available
        ).first()
        
        if not work_schedule:
            return False, "Sem horário de trabalho configurado"
        
        # Verificar se está dentro do expediente
        if not (work_schedule.start_time <= slot_start and 
                slot_end <= work_schedule.end_time):
            return False, "Fora do horário de trabalho"
        
        # Buscar agendamentos existentes
        existing = db.query(Appointment).filter(
            Appointment.professional_id == professional.id,
            Appointment.appointment_date == appointment_date,
            Appointment.status.in_([
                AppointmentStatus.CONFIRMED,
                AppointmentStatus.COMPLETED
            ])
        ).all()
        
        occupied_ranges = [
            (appt.appointment_time, appt.end_time)
            for appt in existing
        ]

        # Buscar breaks customizados se feature flag habilitada E salão permite
        if settings.USE_CUSTOM_BREAKS and salon.allow_custom_breaks:
            professional_breaks = ProfessionalBreakService.get_active_breaks_for_date(
                db=db,
                professional_id=professional.id,
                target_date=appointment_date
            )

            # Converter para break_ranges
            break_ranges = [
                (brk.start_time, brk.end_time)
                for brk in professional_breaks
            ]

            logger.debug(
                "Using custom breaks for professional availability check",
                extra={
                    "event": "custom_breaks_usage",
                    "professional_id": professional.id,
                    "salon_id": salon.id,
                    "target_date": str(appointment_date),
                    "breaks_count": len(professional_breaks),
                    "system": "custom_breaks",
                    "context": "_is_professional_available"
                }
            )
        else:
            # Feature desabilitada ou salão não permite: usar lista vazia
            break_ranges = []

            # Log informando qual o motivo de não usar custom breaks
            if not settings.USE_CUSTOM_BREAKS:
                logger.debug(
                    "Custom breaks feature is DISABLED globally (_is_professional_available)",
                    extra={
                        "event": "custom_breaks_disabled",
                        "salon_id": salon.id,
                        "professional_id": professional.id,
                        "system": "legacy",
                        "context": "_is_professional_available"
                    }
                )
            elif not salon.allow_custom_breaks:
                logger.debug(
                    "Salon does not allow custom breaks (_is_professional_available)",
                    extra={
                        "event": "custom_breaks_disabled_salon",
                        "salon_id": salon.id,
                        "professional_id": professional.id,
                        "system": "legacy",
                        "context": "_is_professional_available"
                    }
                )

        # Breaks agora vêm exclusivamente de ProfessionalBreak
        # Não há fallback para WorkSchedule.break_start/break_end

        if False:  # Legacy code removed
            logger.debug(
                "Legacy WorkSchedule break code removed",
                extra={
                    "event": "custom_breaks_fallback",
                    "professional_id": professional.id,
                    "salon_id": salon.id,
                    "target_date": str(appointment_date),
                    "system": "legacy_fallback",
                    "context": "_is_professional_available"
                }
            )

        # Verificar disponibilidade
        if is_slot_available(
            slot_start=slot_start,
            slot_end=slot_end,
            break_ranges=break_ranges,
            occupied_ranges=occupied_ranges
        ):
            return True, None

        return False, "Horário ocupado"