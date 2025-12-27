#!/usr/bin/env python3
"""
Script de Migração - WorkSchedule breaks → ProfessionalBreak

Migra dados de break_start/break_end (sistema legado) para o novo
sistema de custom breaks (ProfessionalBreak).

Este script é idempotente e pode ser executado múltiplas vezes sem problema.
Ele verifica se um ProfessionalBreak já existe antes de criar, evitando duplicatas.

Uso:
    # Simulação (dry-run) - Padrão, não modifica dados
    python scripts/migrate_breaks_to_professional_breaks.py

    # Executar de verdade
    python scripts/migrate_breaks_to_professional_breaks.py --execute

    # Com logging detalhado
    python scripts/migrate_breaks_to_professional_breaks.py --execute --verbose

    # Salvar relatório em arquivo específico
    python scripts/migrate_breaks_to_professional_breaks.py --execute --output /tmp/migration.json

    # Reverter migração (deleta apenas breaks migrados)
    python scripts/migrate_breaks_to_professional_breaks.py --rollback

Autor: Equipe de Desenvolvimento
Data: 2025-11-18
Fase: 4 - Migração e Dual-Write
"""

import sys
import os
import argparse
import json
import logging
from datetime import datetime, time
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass, asdict

# Adicionar diretório raiz ao path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func, and_, text

from app.core.database import SessionLocal
from app.core.config import settings
from app.models import WorkSchedule, ProfessionalBreak, Professional
from app.models.professional_break import BreakType

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class MigrationStats:
    """
    Estatísticas da migração.

    Attributes:
        processed: Total de WorkSchedules processados
        migrated: Total de ProfessionalBreaks criados
        skipped: Total de registros pulados (já existiam)
        errors: Total de erros encontrados
    """
    processed: int = 0
    migrated: int = 0
    skipped: int = 0
    errors: int = 0

    def to_dict(self) -> Dict:
        """Converte para dicionário."""
        return asdict(self)


@dataclass
class PreMigrationState:
    """Estado do banco antes da migração."""
    work_schedules_total: int = 0
    work_schedules_with_break: int = 0
    professional_breaks_total: int = 0

    def to_dict(self) -> Dict:
        """Converte para dicionário."""
        return asdict(self)


@dataclass
class PostMigrationState:
    """Estado do banco após a migração."""
    professional_breaks_total: int = 0
    validation_passed: bool = False
    duplicates_found: int = 0
    integrity_ok: bool = False

    def to_dict(self) -> Dict:
        """Converte para dicionário."""
        return asdict(self)


class MigrationRunner:
    """
    Executor da migração de dados.

    Responsável por:
    - Coletar WorkSchedules com breaks
    - Migrar para ProfessionalBreak
    - Validar integridade dos dados
    - Gerar relatórios
    """

    def __init__(
        self,
        db: Session,
        dry_run: bool = True,
        verbose: bool = False,
        batch_size: int = 50
    ):
        """
        Inicializa o runner de migração.

        Args:
            db: Sessão do banco de dados
            dry_run: Se True, apenas simula sem modificar dados
            verbose: Se True, mostra logs detalhados
            batch_size: Número de registros por batch de commit
        """
        self.db = db
        self.dry_run = dry_run
        self.verbose = verbose
        self.batch_size = batch_size

        self.stats = MigrationStats()
        self.pre_state = PreMigrationState()
        self.post_state = PostMigrationState()

        self.details: List[Dict[str, Any]] = []
        self.warnings: List[str] = []
        self.errors: List[Dict[str, Any]] = []

        self.migration_id = f"migration_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.start_time = datetime.now()

        # Configurar nível de logging
        if verbose:
            logger.setLevel(logging.DEBUG)
        else:
            logger.setLevel(logging.INFO)

    def run(self) -> Dict:
        """
        Executa o processo completo de migração.

        Returns:
            Dict: Relatório completo da migração
        """
        try:
            logger.info("="*70)
            logger.info(f"INICIANDO MIGRAÇÃO - ID: {self.migration_id}")
            logger.info(f"Modo: {'DRY-RUN (Simulação)' if self.dry_run else 'EXECUÇÃO REAL'}")
            logger.info("="*70)
            logger.info("")

            # Passo 1: Validações pré-migração
            if not self._pre_migration_checks():
                logger.error("❌ Validações pré-migração falharam. Abortando.")
                return self._generate_report()

            # Passo 2: Coletar estado pré-migração
            self._collect_pre_migration_state()

            # Passo 3: Coletar WorkSchedules com breaks
            work_schedules = self._collect_work_schedules_with_breaks()

            if len(work_schedules) == 0:
                logger.warning("⚠️  Nenhum WorkSchedule com break encontrado.")
                logger.info("Nada para migrar. Script finalizado.")
                return self._generate_report()

            logger.info(f"📊 Encontrados {len(work_schedules)} WorkSchedules com breaks")
            logger.info("")

            # Passo 4: Migrar cada schedule
            self._migrate_all_schedules(work_schedules)

            # Passo 5: Validação pós-migração
            self._post_migration_validation()

            # Passo 6: Gerar e retornar relatório
            return self._generate_report()

        except Exception as e:
            logger.exception(f"❌ Erro fatal durante migração: {e}")
            self.errors.append({
                "type": "FATAL_ERROR",
                "message": str(e)
            })
            return self._generate_report()

    def _pre_migration_checks(self) -> bool:
        """
        Executa validações pré-migração.

        Verifica:
        - Conexão com banco de dados
        - Existência das tabelas necessárias
        - Feature flag status

        Returns:
            bool: True se todas as validações passaram
        """
        logger.info("🔍 Executando validações pré-migração...")
        logger.info("")

        try:
            # Check 1: Conexão com banco
            logger.debug("  ✓ Verificando conexão com banco de dados...")
            self.db.execute(text("SELECT 1"))
            logger.info("  ✅ Conexão com banco: OK")

            # Check 2: Tabelas existem
            logger.debug("  ✓ Verificando existência de tabelas...")
            ws_count = self.db.query(func.count(WorkSchedule.id)).scalar()
            pb_count = self.db.query(func.count(ProfessionalBreak.id)).scalar()
            logger.info(f"  ✅ Tabela work_schedules: OK ({ws_count} registros)")
            logger.info(f"  ✅ Tabela professional_breaks: OK ({pb_count} registros)")

            # Check 3: Feature flag status
            logger.debug("  ✓ Verificando feature flag USE_CUSTOM_BREAKS...")
            if settings.USE_CUSTOM_BREAKS:
                logger.info("  ℹ️  Feature flag USE_CUSTOM_BREAKS: ENABLED")
            else:
                logger.warning("  ⚠️  Feature flag USE_CUSTOM_BREAKS: DISABLED")
                logger.warning("     (Migração pode prosseguir, mas custom breaks não estarão ativos)")

            # Check 4: Modo dry-run
            if self.dry_run:
                logger.info("")
                logger.info("🔍 DRY-RUN MODE - Nenhum dado será modificado")
                logger.info("   Para executar de verdade, use: --execute")
            else:
                logger.info("")
                logger.warning("⚠️  MODO DE EXECUÇÃO REAL - Dados serão modificados!")

            logger.info("")
            logger.info("✅ Todas as validações pré-migração passaram")
            logger.info("")

            return True

        except Exception as e:
            logger.error(f"❌ Erro nas validações pré-migração: {e}")
            return False

    def _collect_pre_migration_state(self):
        """Coleta estado do banco antes da migração."""
        logger.debug("📊 Coletando estado pré-migração...")

        self.pre_state.work_schedules_total = self.db.query(
            func.count(WorkSchedule.id)
        ).scalar()

        self.pre_state.work_schedules_with_break = self.db.query(
            func.count(WorkSchedule.id)
        ).filter(
            WorkSchedule.break_start.isnot(None)
        ).scalar()

        self.pre_state.professional_breaks_total = self.db.query(
            func.count(ProfessionalBreak.id)
        ).filter(
            ProfessionalBreak.is_active == True
        ).scalar()

        logger.debug(f"  - WorkSchedules (total): {self.pre_state.work_schedules_total}")
        logger.debug(f"  - WorkSchedules com break: {self.pre_state.work_schedules_with_break}")
        logger.debug(f"  - ProfessionalBreaks (ativos): {self.pre_state.professional_breaks_total}")

    def _collect_work_schedules_with_breaks(self) -> List[WorkSchedule]:
        """
        Coleta todos os WorkSchedules que possuem break_start e break_end.

        Returns:
            List[WorkSchedule]: Lista de schedules com breaks
        """
        logger.debug("🔍 Buscando WorkSchedules com breaks...")

        schedules = self.db.query(WorkSchedule).filter(
            and_(
                WorkSchedule.break_start.isnot(None),
                WorkSchedule.break_end.isnot(None)
            )
        ).order_by(
            WorkSchedule.professional_id,
            WorkSchedule.day_of_week
        ).all()

        logger.debug(f"  - Encontrados: {len(schedules)} schedules")

        return schedules

    def _migrate_all_schedules(self, schedules: List[WorkSchedule]):
        """
        Migra todos os schedules fornecidos.

        Args:
            schedules: Lista de WorkSchedules a migrar
        """
        logger.info(f"🔄 Iniciando migração de {len(schedules)} registros...")
        logger.info(f"   Batch size: {self.batch_size} registros por commit")
        logger.info("")

        batch_count = 0

        for idx, ws in enumerate(schedules, start=1):
            success, message = self._migrate_single_schedule(ws)

            self.stats.processed += 1

            if success:
                batch_count += 1

                # Commit em batch (apenas se não for dry-run)
                if not self.dry_run and batch_count >= self.batch_size:
                    try:
                        self.db.commit()
                        logger.debug(f"  ✓ Batch commit executado ({batch_count} registros)")
                        batch_count = 0
                    except Exception as e:
                        self.db.rollback()
                        logger.error(f"  ❌ Erro no batch commit: {e}")
                        self.errors.append({
                            "type": "BATCH_COMMIT_ERROR",
                            "message": str(e)
                        })

            # Log de progresso a cada 10 registros
            if idx % 10 == 0:
                logger.info(f"  Progresso: {idx}/{len(schedules)} "
                          f"(Migrados: {self.stats.migrated}, "
                          f"Skipped: {self.stats.skipped}, "
                          f"Erros: {self.stats.errors})")

        # Commit final (registros remanescentes)
        if not self.dry_run and batch_count > 0:
            try:
                self.db.commit()
                logger.debug(f"  ✓ Commit final executado ({batch_count} registros)")
            except Exception as e:
                self.db.rollback()
                logger.error(f"  ❌ Erro no commit final: {e}")

        # Se dry-run, fazer rollback de tudo
        if self.dry_run:
            self.db.rollback()
            logger.debug("  ↩️  Rollback executado (dry-run mode)")

        logger.info("")
        logger.info(f"✅ Migração concluída!")
        logger.info(f"   Processados: {self.stats.processed}")
        logger.info(f"   ✅ Migrados: {self.stats.migrated}")
        logger.info(f"   ⏭️  Skipped: {self.stats.skipped}")
        logger.info(f"   ❌ Erros: {self.stats.errors}")
        logger.info("")

    def _migrate_single_schedule(self, ws: WorkSchedule) -> Tuple[bool, Optional[str]]:
        """
        Migra um único WorkSchedule para ProfessionalBreak.

        Args:
            ws: WorkSchedule a migrar

        Returns:
            Tuple[bool, Optional[str]]: (sucesso, mensagem)
        """
        try:
            # Verificar se já existe ProfessionalBreak equivalente
            existing_break = self.db.query(ProfessionalBreak).filter(
                and_(
                    ProfessionalBreak.professional_id == ws.professional_id,
                    ProfessionalBreak.break_type == BreakType.RECURRING,
                    ProfessionalBreak.day_of_week == ws.day_of_week,
                    ProfessionalBreak.start_time == ws.break_start,
                    ProfessionalBreak.end_time == ws.break_end,
                    ProfessionalBreak.is_active == True
                )
            ).first()

            if existing_break:
                # Já existe, skip
                self.stats.skipped += 1

                if self.verbose:
                    logger.debug(
                        f"  ⏭️  [SKIP] WS#{ws.id} - Professional {ws.professional_id}, "
                        f"Dia {ws.day_of_week} - Já existe PB#{existing_break.id}"
                    )

                self.details.append({
                    "work_schedule_id": ws.id,
                    "professional_id": ws.professional_id,
                    "day_of_week": ws.day_of_week,
                    "break_time": f"{ws.break_start}-{ws.break_end}",
                    "action": "skipped",
                    "reason": "already_exists",
                    "professional_break_id": existing_break.id
                })

                return True, "Já existe"

            # Criar novo ProfessionalBreak
            new_break = ProfessionalBreak(
                professional_id=ws.professional_id,
                break_type=BreakType.RECURRING,
                day_of_week=ws.day_of_week,
                start_time=ws.break_start,
                end_time=ws.break_end,
                is_active=True,
                reason="Migrado automaticamente do sistema legado (WorkSchedule)"
            )

            self.db.add(new_break)

            # Flush para obter ID (mas não commit ainda)
            if not self.dry_run:
                self.db.flush()

            self.stats.migrated += 1

            action_verb = "CRIARIA" if self.dry_run else "CRIADO"

            if self.verbose:
                logger.debug(
                    f"  ✅ [{action_verb}] WS#{ws.id} → PB#{new_break.id if not self.dry_run else '?'} - "
                    f"Professional {ws.professional_id}, Dia {ws.day_of_week}, "
                    f"{ws.break_start}-{ws.break_end}"
                )

            self.details.append({
                "work_schedule_id": ws.id,
                "professional_id": ws.professional_id,
                "day_of_week": ws.day_of_week,
                "break_time": f"{ws.break_start}-{ws.break_end}",
                "action": "created" if not self.dry_run else "would_create",
                "professional_break_id": new_break.id if not self.dry_run else None
            })

            return True, "Criado com sucesso"

        except IntegrityError as e:
            self.db.rollback()
            self.stats.errors += 1

            error_msg = f"Violação de constraint: {str(e)}"
            logger.error(f"  ❌ [ERRO] WS#{ws.id}: {error_msg}")

            self.errors.append({
                "work_schedule_id": ws.id,
                "professional_id": ws.professional_id,
                "error_type": "IntegrityError",
                "error_message": str(e)
            })

            return False, error_msg

        except Exception as e:
            self.db.rollback()
            self.stats.errors += 1

            error_msg = f"Erro inesperado: {str(e)}"
            logger.error(f"  ❌ [ERRO] WS#{ws.id}: {error_msg}")

            self.errors.append({
                "work_schedule_id": ws.id,
                "professional_id": ws.professional_id,
                "error_type": type(e).__name__,
                "error_message": str(e)
            })

            return False, error_msg

    def _post_migration_validation(self):
        """
        Executa validações após a migração.

        Verifica:
        - Contagem de registros
        - Integridade de dados
        - Duplicatas
        """
        logger.info("🔍 Executando validações pós-migração...")
        logger.info("")

        # Validação 1: Contagem de registros
        if self.dry_run:
            # Em dry-run, os registros não foram criados de verdade
            self.post_state.professional_breaks_total = self.pre_state.professional_breaks_total
        else:
            self.post_state.professional_breaks_total = self.db.query(
                func.count(ProfessionalBreak.id)
            ).filter(
                ProfessionalBreak.is_active == True
            ).scalar()

        expected_total = self.pre_state.professional_breaks_total + self.stats.migrated

        if not self.dry_run:
            if self.post_state.professional_breaks_total >= expected_total:
                logger.info(f"  ✅ Contagem de registros: OK")
                logger.info(f"     Antes: {self.pre_state.professional_breaks_total}")
                logger.info(f"     Criados: {self.stats.migrated}")
                logger.info(f"     Depois: {self.post_state.professional_breaks_total}")
            else:
                logger.warning(f"  ⚠️  Contagem de registros: ATENÇÃO")
                logger.warning(f"     Esperado: >= {expected_total}")
                logger.warning(f"     Encontrado: {self.post_state.professional_breaks_total}")
                self.warnings.append(
                    f"Contagem de ProfessionalBreaks menor que esperado: "
                    f"{self.post_state.professional_breaks_total} < {expected_total}"
                )

        # Validação 2: Integridade de dados
        if not self.dry_run:
            invalid_breaks = self.db.query(ProfessionalBreak).filter(
                and_(
                    ProfessionalBreak.break_type == BreakType.RECURRING,
                    ProfessionalBreak.is_active == True,
                    ProfessionalBreak.reason.like("Migrado automaticamente%"),
                    ProfessionalBreak.end_time <= ProfessionalBreak.start_time
                )
            ).count()

            if invalid_breaks == 0:
                logger.info(f"  ✅ Integridade de horários: OK")
                self.post_state.integrity_ok = True
            else:
                logger.error(f"  ❌ Integridade de horários: FALHOU")
                logger.error(f"     Encontrados {invalid_breaks} breaks com horários inválidos")
                self.post_state.integrity_ok = False
        else:
            self.post_state.integrity_ok = True  # Assume OK em dry-run

        # Validação 3: Duplicatas
        if not self.dry_run:
            duplicates = self.db.query(
                ProfessionalBreak.professional_id,
                ProfessionalBreak.day_of_week,
                ProfessionalBreak.start_time,
                ProfessionalBreak.end_time,
                func.count(ProfessionalBreak.id).label('count')
            ).filter(
                and_(
                    ProfessionalBreak.break_type == BreakType.RECURRING,
                    ProfessionalBreak.is_active == True
                )
            ).group_by(
                ProfessionalBreak.professional_id,
                ProfessionalBreak.day_of_week,
                ProfessionalBreak.start_time,
                ProfessionalBreak.end_time
            ).having(
                func.count(ProfessionalBreak.id) > 1
            ).all()

            self.post_state.duplicates_found = len(duplicates)

            if self.post_state.duplicates_found == 0:
                logger.info(f"  ✅ Detecção de duplicatas: OK (nenhuma duplicata)")
            else:
                logger.warning(f"  ⚠️  Detecção de duplicatas: {self.post_state.duplicates_found} grupos duplicados")
                for dup in duplicates:
                    logger.warning(f"     - Professional {dup.professional_id}, Dia {dup.day_of_week}: {dup.count} registros")
        else:
            self.post_state.duplicates_found = 0

        # Resultado final da validação
        if self.dry_run:
            self.post_state.validation_passed = True  # Sempre OK em dry-run
        else:
            self.post_state.validation_passed = (
                self.post_state.integrity_ok and
                self.post_state.duplicates_found == 0 and
                self.stats.errors == 0
            )

        logger.info("")
        if self.post_state.validation_passed:
            logger.info("✅ Validações pós-migração: TODAS PASSARAM")
        else:
            logger.warning("⚠️  Validações pós-migração: ATENÇÃO - Ver detalhes acima")
        logger.info("")

    def _generate_report(self) -> Dict:
        """
        Gera relatório completo da migração.

        Returns:
            Dict: Relatório em formato JSON
        """
        end_time = datetime.now()
        duration = (end_time - self.start_time).total_seconds()

        report = {
            "migration_id": self.migration_id,
            "executed_at": self.start_time.isoformat(),
            "mode": "dry_run" if self.dry_run else "execute",
            "duration_seconds": round(duration, 2),

            "pre_migration": self.pre_state.to_dict(),
            "migration_stats": self.stats.to_dict(),
            "post_migration": self.post_state.to_dict(),

            "details": self.details if self.verbose else [],
            "warnings": self.warnings,
            "errors": self.errors
        }

        return report

    def print_console_report(self, report: Dict):
        """
        Imprime relatório formatado no console.

        Args:
            report: Relatório gerado por _generate_report()
        """
        print("\n")
        print("╔" + "="*68 + "╗")
        print("║" + " "*10 + "RELATÓRIO DE MIGRAÇÃO - WorkSchedule → ProfessionalBreak" + " "*1 + "║")
        print("╠" + "="*68 + "╣")

        # Modo
        mode_str = "DRY-RUN (Simulação)" if report['mode'] == 'dry_run' else "EXECUÇÃO REAL"
        print(f"║  Modo: {mode_str:<59} ║")
        print(f"║  ID: {report['migration_id']:<61} ║")
        print(f"║  Executado em: {report['executed_at']:<52} ║")
        print(f"║  Duração: {report['duration_seconds']}s{' '*(59-len(str(report['duration_seconds'])))} ║")

        print("╠" + "="*68 + "╣")
        print("║  ESTADO PRÉ-MIGRAÇÃO" + " "*47 + "║")
        pre = report['pre_migration']
        print(f"║    WorkSchedules (total): {pre['work_schedules_total']:<42} ║")
        print(f"║    WorkSchedules com break: {pre['work_schedules_with_break']:<40} ║")
        print(f"║    ProfessionalBreaks (existentes): {pre['professional_breaks_total']:<32} ║")

        print("╠" + "="*68 + "╣")
        print("║  RESULTADOS DA MIGRAÇÃO" + " "*44 + "║")
        stats = report['migration_stats']
        print(f"║    ✅ Processados: {stats['processed']:<49} ║")
        print(f"║    ✅ Criados: {stats['migrated']:<53} ║")
        print(f"║    ⏭️  Skipped (já existiam): {stats['skipped']:<39} ║")
        print(f"║    ❌ Erros: {stats['errors']:<55} ║")

        print("╠" + "="*68 + "╣")
        print("║  VALIDAÇÃO PÓS-MIGRAÇÃO" + " "*44 + "║")
        post = report['post_migration']
        print(f"║    ProfessionalBreaks (total): {post['professional_breaks_total']:<35} ║")

        validation_icon = "✅" if post['validation_passed'] else "❌"
        validation_text = "PASSOU" if post['validation_passed'] else "FALHOU"
        print(f"║    {validation_icon} Validação geral: {validation_text:<43} ║")

        integrity_icon = "✅" if post['integrity_ok'] else "❌"
        print(f"║    {integrity_icon} Integridade de dados: {'OK' if post['integrity_ok'] else 'FALHOU':<39} ║")

        dup_icon = "✅" if post['duplicates_found'] == 0 else "⚠️"
        print(f"║    {dup_icon} Duplicatas: {post['duplicates_found']:<50} ║")

        print("╠" + "="*68 + "╣")

        # Status final
        if report['mode'] == 'dry_run':
            print("║  STATUS: 🔍 SIMULAÇÃO CONCLUÍDA (dados NÃO foram modificados)" + " "*7 + "║")
        elif post['validation_passed'] and stats['errors'] == 0:
            print("║  STATUS: ✅ MIGRAÇÃO CONCLUÍDA COM SUCESSO" + " "*26 + "║")
        elif stats['errors'] > 0:
            print("║  STATUS: ⚠️  MIGRAÇÃO CONCLUÍDA COM ERROS (ver log acima)" + " "*11 + "║")
        else:
            print("║  STATUS: ⚠️  MIGRAÇÃO CONCLUÍDA COM AVISOS (ver log acima)" + " "*10 + "║")

        print("╚" + "="*68 + "╝")
        print("\n")


def rollback_migration(db: Session, dry_run: bool = True, verbose: bool = False) -> Dict:
    """
    Reverte migração deletando ProfessionalBreaks criados.

    Deleta apenas breaks com reason="Migrado automaticamente%".

    Args:
        db: Sessão do banco de dados
        dry_run: Se True, apenas simula
        verbose: Se True, mostra logs detalhados

    Returns:
        Dict: Relatório da reversão
    """
    logger.info("="*70)
    logger.info("ROLLBACK DE MIGRAÇÃO")
    logger.info(f"Modo: {'DRY-RUN (Simulação)' if dry_run else 'EXECUÇÃO REAL'}")
    logger.info("="*70)
    logger.info("")

    # Buscar breaks migrados
    migrated_breaks = db.query(ProfessionalBreak).filter(
        ProfessionalBreak.reason.like("Migrado automaticamente%")
    ).all()

    count = len(migrated_breaks)

    if count == 0:
        logger.info("ℹ️  Nenhum ProfessionalBreak migrado encontrado.")
        logger.info("   Nada para reverter.")
        return {
            "action": "rollback",
            "mode": "dry_run" if dry_run else "execute",
            "deleted": 0,
            "message": "Nenhum registro para deletar"
        }

    logger.info(f"📊 Encontrados {count} ProfessionalBreaks migrados")
    logger.info("")

    # Confirmação (apenas em modo execute)
    if not dry_run:
        print(f"⚠️  ATENÇÃO: Isso deletará {count} ProfessionalBreaks migrados!")
        confirmation = input("Digite 'yes' para confirmar: ")

        if confirmation.lower() != 'yes':
            logger.info("❌ Rollback cancelado pelo usuário.")
            return {
                "action": "rollback",
                "mode": "execute",
                "deleted": 0,
                "message": "Cancelado pelo usuário"
            }

    # Deletar (soft-delete)
    deleted_count = 0
    for pb in migrated_breaks:
        try:
            if verbose:
                logger.debug(f"  {'DELETARIA' if dry_run else 'DELETANDO'} PB#{pb.id} - "
                           f"Professional {pb.professional_id}, Dia {pb.day_of_week}")

            if not dry_run:
                pb.is_active = False  # Soft delete

            deleted_count += 1

        except Exception as e:
            logger.error(f"  ❌ Erro ao deletar PB#{pb.id}: {e}")

    # Commit
    if not dry_run:
        try:
            db.commit()
            logger.info(f"✅ Rollback concluído: {deleted_count} registros deletados")
        except Exception as e:
            db.rollback()
            logger.error(f"❌ Erro ao fazer commit: {e}")
            return {
                "action": "rollback",
                "mode": "execute",
                "deleted": 0,
                "error": str(e)
            }
    else:
        db.rollback()
        logger.info(f"🔍 Simulação: {deleted_count} registros SERIAM deletados")

    logger.info("")

    return {
        "action": "rollback",
        "mode": "dry_run" if dry_run else "execute",
        "deleted": deleted_count,
        "message": "Rollback concluído com sucesso"
    }


def main():
    """
    Ponto de entrada CLI do script.
    """
    parser = argparse.ArgumentParser(
        description='Migração de breaks do WorkSchedule para ProfessionalBreak',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos de uso:

  # Simulação (dry-run) - Padrão
  python %(prog)s

  # Executar de verdade
  python %(prog)s --execute

  # Verbose + output customizado
  python %(prog)s --execute --verbose --output /tmp/migration.json

  # Rollback (reverter migração)
  python %(prog)s --rollback

  # Rollback em dry-run
  python %(prog)s --rollback --dry-run
        """
    )

    parser.add_argument(
        '--execute',
        action='store_true',
        help='Executar migração de verdade (padrão é dry-run)'
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        default=True,
        help='Modo simulação - não modifica dados (padrão)'
    )

    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Logging detalhado'
    )

    parser.add_argument(
        '--batch-size',
        type=int,
        default=50,
        help='Tamanho do batch para commits (padrão: 50)'
    )

    parser.add_argument(
        '--output',
        type=str,
        help='Arquivo de saída para relatório JSON'
    )

    parser.add_argument(
        '--rollback',
        action='store_true',
        help='Reverter migração (deleta apenas breaks migrados)'
    )

    args = parser.parse_args()

    # Se --execute foi passado, desabilitar dry-run
    if args.execute:
        dry_run = False
    else:
        dry_run = args.dry_run

    # Criar sessão do banco
    db = SessionLocal()

    try:
        if args.rollback:
            # Modo rollback
            report = rollback_migration(db, dry_run=dry_run, verbose=args.verbose)

            # Salvar relatório
            if args.output:
                with open(args.output, 'w') as f:
                    json.dump(report, f, indent=2, default=str)
                print(f"📄 Relatório salvo em: {args.output}")

        else:
            # Modo migração normal
            runner = MigrationRunner(
                db=db,
                dry_run=dry_run,
                verbose=args.verbose,
                batch_size=args.batch_size
            )

            report = runner.run()

            # Imprimir relatório no console
            runner.print_console_report(report)

            # Salvar relatório em arquivo JSON
            if args.output:
                output_file = args.output
            else:
                output_file = f"{report['migration_id']}_report.json"

            with open(output_file, 'w') as f:
                json.dump(report, f, indent=2, default=str)

            print(f"📄 Relatório JSON salvo em: {output_file}")
            print("")

    except Exception as e:
        logger.exception(f"❌ Erro fatal: {e}")
        return 1

    finally:
        db.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())
