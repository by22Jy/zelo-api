# ============================================
# app/core/validators.py
# ============================================
"""
Validadores customizados para regras de negócio.

Funções reutilizáveis de validação que podem ser usadas
em múltiplos services e endpoints.
"""

from datetime import date, time, datetime, timedelta, timezone
from typing import Optional
from decimal import Decimal

from app.core.exceptions import InvalidOperationException


class AppointmentValidators:
    """
    Validadores específicos para agendamentos.
    """
    
    @staticmethod
    def validate_appointment_date_range(
        appointment_date: date,
        salon_max_booking_days: int
    ) -> None:
        """
        Valida se data está dentro do range permitido.
        
        Regras:
        - Não pode ser no passado
        - Não pode exceder max_booking_days no futuro
        
        Args:
            appointment_date: Data do agendamento
            salon_max_booking_days: Máximo de dias permitido
            
        Raises:
            InvalidOperationException: Se data inválida
        """
        today = date.today()
        
        # Não pode ser no passado
        if appointment_date < today:
            raise InvalidOperationException(
                "Data do agendamento não pode ser no passado"
            )
        
        # Não pode exceder limite futuro
        max_date = today + timedelta(days=salon_max_booking_days)
        if appointment_date > max_date:
            raise InvalidOperationException(
                f"Agendamento pode ser feito com até {salon_max_booking_days} dias de antecedência"
            )
    
    @staticmethod
    def validate_business_hours(
        appointment_time: time,
        start_time: time,
        end_time: time,
        service_duration_minutes: int
    ) -> None:
        """
        Valida se horário está dentro do expediente.
        
        Args:
            appointment_time: Horário do agendamento
            start_time: Início do expediente
            end_time: Fim do expediente
            service_duration_minutes: Duração do serviço
            
        Raises:
            InvalidOperationException: Se horário inválido
        """
        from app.utils.time_slots import add_minutes_to_time
        
        # Calcular end_time do agendamento
        appointment_end = add_minutes_to_time(
            appointment_time,
            service_duration_minutes
        )
        
        # Validar se está dentro do expediente
        if appointment_time < start_time:
            raise InvalidOperationException(
                f"Horário de início ({appointment_time}) está antes do expediente ({start_time})"
            )
        
        if appointment_end > end_time:
            raise InvalidOperationException(
                f"Serviço não pode ser concluído dentro do expediente. "
                f"Término previsto: {appointment_end}, Fim do expediente: {end_time}"
            )
    
    @staticmethod
    def validate_minimum_advance_notice(
        appointment_date: date,
        appointment_time: time,
        min_booking_minutes: int
    ) -> None:
        """
        Valida antecedência mínima para agendamento.
        
        Args:
            appointment_date: Data do agendamento
            appointment_time: Horário do agendamento
            min_booking_minutes: Minutos mínimos de antecedência
            
        Raises:
            InvalidOperationException: Se não atende antecedência
        """
        now = datetime.now(timezone.utc)
        appointment_datetime = datetime.combine(
            appointment_date,
            appointment_time
        ).replace(tzinfo=timezone.utc)
        
        min_required_datetime = now + timedelta(minutes=min_booking_minutes)
        
        if appointment_datetime < min_required_datetime:
            from app.utils.time_slots import format_minutes_to_text
            advance_text = format_minutes_to_text(min_booking_minutes)
            
            raise InvalidOperationException(
                f"Agendamento deve ser feito com pelo menos {advance_text} de antecedência"
            )
    
    @staticmethod
    def validate_service_price(price: Decimal) -> None:
        """
        Valida se preço do serviço é válido.
        
        Args:
            price: Preço a validar
            
        Raises:
            InvalidOperationException: Se preço inválido
        """
        if price < Decimal("0.00"):
            raise InvalidOperationException(
                "Preço não pode ser negativo"
            )
        
        if price > Decimal("9999.99"):
            raise InvalidOperationException(
                "Preço excede limite máximo (R$ 9.999,99)"
            )
    
    @staticmethod
    def validate_service_duration(duration_minutes: int) -> None:
        """
        Valida se duração do serviço é válida.
        
        Args:
            duration_minutes: Duração em minutos
            
        Raises:
            InvalidOperationException: Se duração inválida
        """
        if duration_minutes < 5:
            raise InvalidOperationException(
                "Duração mínima do serviço é 5 minutos"
            )
        
        if duration_minutes > 480:  # 8 horas
            raise InvalidOperationException(
                "Duração máxima do serviço é 8 horas (480 minutos)"
            )
    
    @staticmethod
    def validate_phone_format(phone: str) -> bool:
        """
        Valida formato de telefone brasileiro.
        
        Args:
            phone: Telefone a validar
            
        Returns:
            True se válido
            
        Raises:
            InvalidOperationException: Se formato inválido
        """
        import re
        
        # Formato: (XX) XXXXX-XXXX ou (XX) XXXX-XXXX
        pattern = r'^\(\d{2}\) \d{4,5}-\d{4}$'
        
        if not re.match(pattern, phone):
            raise InvalidOperationException(
                "Formato de telefone inválido. Use: (XX) XXXXX-XXXX ou (XX) XXXX-XXXX"
            )
        
        return True


class SalonValidators:
    """
    Validadores específicos para salões.
    """
    
    @staticmethod
    def validate_salon_config(
        min_booking_minutes: int,
        max_booking_days: int
    ) -> None:
        """
        Valida configurações do salão.
        
        Args:
            min_booking_minutes: Antecedência mínima
            max_booking_days: Máximo de dias no futuro
            
        Raises:
            InvalidOperationException: Se config inválida
        """
        # Validar min_booking_minutes
        if min_booking_minutes < 0:
            raise InvalidOperationException(
                "Antecedência mínima não pode ser negativa"
            )
        
        if min_booking_minutes > 10080:  # 1 semana
            raise InvalidOperationException(
                "Antecedência mínima não pode exceder 1 semana (10.080 minutos)"
            )
        
        # Validar max_booking_days
        if max_booking_days < 1:
            raise InvalidOperationException(
                "Máximo de dias no futuro deve ser pelo menos 1"
            )
        
        if max_booking_days > 365:
            raise InvalidOperationException(
                "Máximo de dias no futuro não pode exceder 1 ano (365 dias)"
            )


class WorkScheduleValidators:
    """
    Validadores para horários de trabalho.
    """
    
    @staticmethod
    def validate_work_schedule_times(
        start_time: time,
        end_time: time,
        break_start: Optional[time],
        break_end: Optional[time]
    ) -> None:
        """
        Valida horários de trabalho.
        
        Args:
            start_time: Início do expediente
            end_time: Fim do expediente
            break_start: Início do break
            break_end: Fim do break
            
        Raises:
            InvalidOperationException: Se horários inválidos
        """
        # Validar horário de trabalho
        if end_time <= start_time:
            raise InvalidOperationException(
                "Horário de fim deve ser posterior ao início"
            )
        
        # Validar duração do expediente (mínimo 1 hora)
        from app.utils.time_slots import calculate_duration_minutes
        duration = calculate_duration_minutes(start_time, end_time)
        
        if duration < 60:
            raise InvalidOperationException(
                "Expediente deve ter duração mínima de 1 hora"
            )
        
        # Validar break (se fornecido)
        if break_start and break_end:
            if break_end <= break_start:
                raise InvalidOperationException(
                    "Horário de fim do break deve ser posterior ao início"
                )
            
            # Break deve estar dentro do expediente
            if break_start < start_time or break_end > end_time:
                raise InvalidOperationException(
                    "Break deve estar dentro do horário de expediente"
                )
            
            # Break deve ter pelo menos 15 minutos
            break_duration = calculate_duration_minutes(break_start, break_end)
            if break_duration < 15:
                raise InvalidOperationException(
                    "Break deve ter duração mínima de 15 minutos"
                )