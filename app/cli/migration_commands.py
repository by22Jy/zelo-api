"""
Migration CLI Commands

Comandos CLI para monitorar e gerenciar a migração de custom breaks.

Uso:
    python -m app migration-status [--json] [--detailed]
"""

import json
from typing import Dict, List, Any

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.core.database import SessionLocal
from app.core.config import settings
from app.models import (
    Salon,
    Professional,
    WorkSchedule,
    ProfessionalBreak,
)
from app.models.professional_break import BreakType


def migration_status_command(json_output: bool = False, detailed: bool = False):
    """
    Comando CLI: migration-status

    Exibe status da migração de custom breaks.

    Args:
        json_output: Se True, retorna JSON
        detailed: Se True, mostra relatório detalhado
    """
    db = SessionLocal()

    try:
        monitor = MigrationMonitor(db)
        metrics = monitor.get_metrics()

        if json_output:
            output_data = {"metrics": metrics}

            if detailed:
                output_data["detailed_report"] = monitor.get_detailed_report()

            print(json.dumps(output_data, indent=2, default=str))
        else:
            print(format_table_output(metrics))

            if detailed:
                detailed_report = monitor.get_detailed_report()
                print(format_detailed_report(detailed_report))

            print("\n💡 Dicas:")
            print("   - Use --json para output programático")
            print("   - Use --detailed para ver lista de profissionais")
            print("   - Execute periodicamente para acompanhar progresso")

    finally:
        db.close()


class MigrationMonitor:
    """Monitor de status da migração para custom breaks."""

    def __init__(self, db: Session):
        self.db = db

    def get_metrics(self) -> Dict[str, Any]:
        """Coleta todas as métricas de migração."""
        from datetime import datetime

        return {
            "timestamp": datetime.utcnow().isoformat(),
            "feature_flag": self._get_feature_flag_status(),
            "salons": self._get_salon_metrics(),
            "professionals": self._get_professional_metrics(),
            "work_schedules": self._get_work_schedule_metrics(),
            "professional_breaks": self._get_professional_break_metrics(),
            "sync": self._get_sync_metrics(),
            "adoption": self._calculate_adoption_rate(),
        }

    def _get_feature_flag_status(self) -> Dict[str, Any]:
        """Retorna status da feature flag."""
        return {
            "enabled": settings.USE_CUSTOM_BREAKS,
            "env_var": "USE_CUSTOM_BREAKS",
        }

    def _get_salon_metrics(self) -> Dict[str, Any]:
        """Métricas relacionadas a salões."""
        total_salons = self.db.query(Salon).count()

        salons_with_custom_breaks = self.db.query(Salon).filter(
            Salon.allow_custom_breaks == True
        ).count()

        adoption_rate = (
            (salons_with_custom_breaks / total_salons * 100)
            if total_salons > 0 else 0
        )

        return {
            "total": total_salons,
            "with_custom_breaks_enabled": salons_with_custom_breaks,
            "with_custom_breaks_disabled": total_salons - salons_with_custom_breaks,
            "adoption_rate_percent": round(adoption_rate, 1),
        }

    def _get_professional_metrics(self) -> Dict[str, Any]:
        """Métricas relacionadas a profissionais."""
        total_professionals = self.db.query(Professional).filter(
            Professional.is_active == True
        ).count()

        professionals_with_breaks = self.db.query(
            func.count(func.distinct(ProfessionalBreak.professional_id))
        ).filter(
            ProfessionalBreak.is_active == True
        ).scalar()

        professionals_in_enabled_salons = self.db.query(Professional).join(
            Salon, Professional.salon_id == Salon.id
        ).filter(
            Professional.is_active == True,
            Salon.allow_custom_breaks == True
        ).count()

        return {
            "total_active": total_professionals,
            "with_custom_breaks": professionals_with_breaks or 0,
            "in_enabled_salons": professionals_in_enabled_salons,
            "without_custom_breaks": total_professionals - (professionals_with_breaks or 0),
        }

    def _get_work_schedule_metrics(self) -> Dict[str, Any]:
        """Métricas relacionadas a WorkSchedules."""
        total_schedules = self.db.query(WorkSchedule).filter(
            WorkSchedule.is_available == True
        ).count()

        schedules_with_break = self.db.query(WorkSchedule).filter(
            WorkSchedule.is_available == True,
            WorkSchedule.break_start.isnot(None),
            WorkSchedule.break_end.isnot(None)
        ).count()

        schedules_without_break = total_schedules - schedules_with_break

        return {
            "total": total_schedules,
            "with_break": schedules_with_break,
            "without_break": schedules_without_break,
            "break_usage_percent": round(
                (schedules_with_break / total_schedules * 100) if total_schedules > 0 else 0,
                1
            ),
        }

    def _get_professional_break_metrics(self) -> Dict[str, Any]:
        """Métricas relacionadas a ProfessionalBreaks."""
        total_active_breaks = self.db.query(ProfessionalBreak).filter(
            ProfessionalBreak.is_active == True
        ).count()

        recurring_breaks = self.db.query(ProfessionalBreak).filter(
            ProfessionalBreak.is_active == True,
            ProfessionalBreak.break_type == BreakType.RECURRING
        ).count()

        ponctual_breaks = self.db.query(ProfessionalBreak).filter(
            ProfessionalBreak.is_active == True,
            ProfessionalBreak.break_type == BreakType.PONCTUAL
        ).count()

        avg_breaks_per_professional = self.db.query(
            func.avg(func.count(ProfessionalBreak.id))
        ).filter(
            ProfessionalBreak.is_active == True
        ).group_by(
            ProfessionalBreak.professional_id
        ).scalar()

        return {
            "total_active": total_active_breaks,
            "recurring": recurring_breaks,
            "ponctual": ponctual_breaks,
            "avg_per_professional": round(float(avg_breaks_per_professional or 0), 1),
        }

    def _get_sync_metrics(self) -> Dict[str, Any]:
        """Verifica sincronização entre WorkSchedule e ProfessionalBreak."""
        schedules_with_break = self.db.query(WorkSchedule).filter(
            WorkSchedule.is_available == True,
            WorkSchedule.break_start.isnot(None),
            WorkSchedule.break_end.isnot(None)
        ).all()

        synced_count = 0
        unsynced_count = 0

        for schedule in schedules_with_break:
            professional_break = self.db.query(ProfessionalBreak).filter(
                ProfessionalBreak.professional_id == schedule.professional_id,
                ProfessionalBreak.break_type == BreakType.RECURRING,
                ProfessionalBreak.day_of_week == schedule.day_of_week,
                ProfessionalBreak.is_active == True
            ).first()

            if professional_break:
                synced_count += 1
            else:
                unsynced_count += 1

        total = synced_count + unsynced_count
        sync_rate = (synced_count / total * 100) if total > 0 else 100

        return {
            "total_schedules_with_break": total,
            "synced": synced_count,
            "unsynced": unsynced_count,
            "sync_rate_percent": round(sync_rate, 1),
            "status": "GOOD" if sync_rate >= 95 else "WARNING" if sync_rate >= 80 else "CRITICAL",
        }

    def _calculate_adoption_rate(self) -> Dict[str, Any]:
        """Calcula taxa de adoção global do sistema de custom breaks."""
        salon_metrics = self._get_salon_metrics()
        salon_adoption = salon_metrics["adoption_rate_percent"]

        prof_metrics = self._get_professional_metrics()
        if prof_metrics["total_active"] > 0:
            prof_adoption = (
                prof_metrics["with_custom_breaks"] /
                prof_metrics["total_active"] * 100
            )
        else:
            prof_adoption = 0

        break_metrics = self._get_professional_break_metrics()
        breaks_created = break_metrics["total_active"] > 0

        return {
            "salon_adoption_percent": round(salon_adoption, 1),
            "professional_adoption_percent": round(prof_adoption, 1),
            "breaks_created": breaks_created,
            "overall_status": self._get_overall_status(salon_adoption, prof_adoption),
        }

    def _get_overall_status(self, salon_adoption: float, prof_adoption: float) -> str:
        """Determina status geral da migração."""
        avg_adoption = (salon_adoption + prof_adoption) / 2

        if avg_adoption >= 80:
            return "ROLLOUT_COMPLETE"
        elif avg_adoption >= 50:
            return "ROLLOUT_PROGRESS"
        elif avg_adoption >= 20:
            return "PILOT_PHASE"
        elif avg_adoption > 0:
            return "TESTING_PHASE"
        else:
            return "NOT_STARTED"

    def get_detailed_report(self) -> List[Dict[str, Any]]:
        """Retorna relatório detalhado por profissional."""
        professionals = self.db.query(Professional).join(
            Salon, Professional.salon_id == Salon.id
        ).filter(
            Professional.is_active == True,
            Salon.allow_custom_breaks == True
        ).all()

        report = []

        for prof in professionals:
            schedules_with_break = self.db.query(WorkSchedule).filter(
                WorkSchedule.professional_id == prof.id,
                WorkSchedule.is_available == True,
                WorkSchedule.break_start.isnot(None)
            ).count()

            professional_breaks = self.db.query(ProfessionalBreak).filter(
                ProfessionalBreak.professional_id == prof.id,
                ProfessionalBreak.is_active == True
            ).count()

            report.append({
                "professional_id": prof.id,
                "professional_name": prof.name,
                "salon_id": prof.salon_id,
                "salon_name": prof.salon.name,
                "work_schedules_with_break": schedules_with_break,
                "professional_breaks_count": professional_breaks,
                "needs_migration": schedules_with_break > 0 and professional_breaks == 0,
            })

        report.sort(key=lambda x: (not x["needs_migration"], x["salon_id"]))

        return report


def format_table_output(metrics: Dict[str, Any]) -> str:
    """Formata output em tabela ASCII."""
    feature_status = "ENABLED" if metrics["feature_flag"]["enabled"] else "DISABLED"

    sync_status = metrics["sync"]["status"]
    sync_color = {
        "GOOD": "✅",
        "WARNING": "⚠️",
        "CRITICAL": "🔴",
    }.get(sync_status, "")

    output = []
    output.append("╔════════════════════════════════════════════════╗")
    output.append("║  Custom Breaks Migration Status                ║")
    output.append("╠════════════════════════════════════════════════╣")
    output.append(f"║  Feature Flag (Global): {feature_status:<22}║")
    output.append(f"║  Total Salons: {metrics['salons']['total']:<33}║")
    output.append(
        f"║  Salons with Custom Breaks: {metrics['salons']['with_custom_breaks_enabled']} "
        f"({metrics['salons']['adoption_rate_percent']}%){' ' * (16 - len(str(metrics['salons']['with_custom_breaks_enabled'])) - len(str(metrics['salons']['adoption_rate_percent'])))}║"
    )
    output.append(f"║  Active Professional Breaks: {metrics['professional_breaks']['total_active']:<18}║")
    output.append(f"║  WorkSchedules with Break: {metrics['work_schedules']['with_break']:<20}║")
    output.append(
        f"║  Sync Status: {sync_color} {sync_status} "
        f"({metrics['sync']['sync_rate_percent']}% sync rate){' ' * (17 - len(sync_status) - len(str(metrics['sync']['sync_rate_percent'])))}║"
    )
    output.append(f"║  Overall Migration: {metrics['adoption']['overall_status']:<26}║")
    output.append("╚════════════════════════════════════════════════╝")

    return "\n".join(output)


def format_detailed_report(report: List[Dict[str, Any]]) -> str:
    """Formata relatório detalhado."""
    output = []
    output.append("\n" + "=" * 100)
    output.append("DETAILED REPORT - Professional Status")
    output.append("=" * 100)
    output.append(
        f"{'ID':<6} {'Professional':<25} {'Salon':<25} {'WS w/ Break':<12} {'Custom Breaks':<15} {'Needs Migration'}"
    )
    output.append("-" * 100)

    for item in report:
        needs_migration_marker = "⚠️  YES" if item["needs_migration"] else "✅ No"

        output.append(
            f"{item['professional_id']:<6} "
            f"{item['professional_name'][:24]:<25} "
            f"{item['salon_name'][:24]:<25} "
            f"{item['work_schedules_with_break']:<12} "
            f"{item['professional_breaks_count']:<15} "
            f"{needs_migration_marker}"
        )

    output.append("-" * 100)
    output.append(f"Total professionals: {len(report)}")
    output.append(
        f"Needs migration: {sum(1 for r in report if r['needs_migration'])}"
    )
    output.append("")

    return "\n".join(output)
