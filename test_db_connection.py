# ============================================
# test_db_connection.py - ATUALIZADO
# ============================================
"""
Script para testar conexão com banco e criar dados de teste.

ATUALIZADO: Usa bcrypt diretamente ao invés de passlib
"""

from sqlalchemy.orm import Session
from sqlalchemy import text
from app.core.database import SessionLocal, engine
from app.models import Base, Salon, Professional, ProfessionalRole

# ✅ Importar do novo módulo security
from app.core.security import hash_password, verify_password


def test_connection():
    """Testa se consegue conectar no banco"""
    print("🔍 Testando conexão com banco...")
    
    try:
        db = SessionLocal()
        result = db.execute(text("SELECT 1"))
        print("✅ Conexão com banco OK!")
        db.close()
        return True
    except Exception as e:
        print(f"❌ Erro ao conectar: {e}")
        return False


def check_tables():
    """Verifica se as tabelas existem"""
    print("\n🔍 Verificando tabelas...")
    
    try:
        db = SessionLocal()
        
        salons_count = db.query(Salon).count()
        professionals_count = db.query(Professional).count()
        
        print(f"✅ Tabela 'salons': {salons_count} registros")
        print(f"✅ Tabela 'professionals': {professionals_count} registros")
        
        db.close()
        return True
    except Exception as e:
        print(f"❌ Erro ao verificar tabelas: {e}")
        return False


def create_test_data():
    """Cria dados de teste"""
    print("\n🔍 Criando dados de teste...")
    
    try:
        db = SessionLocal()
        
        # Verificar se já existe dados
        existing = db.query(Salon).first()
        if existing:
            print("⚠️  Já existem dados no banco. Pulando criação.")
            db.close()
            return
        
        # Criar salão de teste
        salon = Salon(
            name="Salão Beleza Total",
            address="Rua das Flores, 123",
            phone="(41) 99999-9999",
            is_active=True
        )
        db.add(salon)
        db.flush()
        
        print(f"✅ Salão criado: ID={salon.id}, Nome='{salon.name}'")
        
        # ✅ Usar função hash_password do security.py
        password_hash = hash_password("senha123")
        
        professional = Professional(
            email="dono@salao.com",
            name="João Silva",
            password_hash=password_hash,
            role=ProfessionalRole.OWNER,
            salon_id=salon.id,
            is_active=True
        )
        db.add(professional)
        db.commit()
        
        print(f"✅ Profissional criado: ID={professional.id}, Email='{professional.email}'")
        print(f"   Senha: senha123")
        print(f"   Role: {professional.role.value}")
        
        # ✅ Testar verificação de senha
        print("\n🔍 Testando verificação de senha...")
        if verify_password("senha123", password_hash):
            print("✅ Verificação de senha funcionando!")
        else:
            print("❌ Erro na verificação de senha!")
        
        db.close()
        
        print("\n🎉 Dados de teste criados com sucesso!")
        print("\n📝 Use estas credenciais para testar:")
        print("   Email: dono@salao.com")
        print("   Senha: senha123")
        
    except Exception as e:
        print(f"❌ Erro ao criar dados: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
        db.close()


def list_all_data():
    """Lista todos os dados do banco"""
    print("\n📊 Listando todos os dados...")
    
    try:
        db = SessionLocal()
        
        salons = db.query(Salon).all()
        print(f"\n🏢 Salões ({len(salons)}):")
        for salon in salons:
            print(f"   - ID: {salon.id}, Nome: '{salon.name}', Ativo: {salon.is_active}")
        
        professionals = db.query(Professional).all()
        print(f"\n👤 Profissionais ({len(professionals)}):")
        for prof in professionals:
            print(f"   - ID: {prof.id}, Email: '{prof.email}', "
                  f"Role: {prof.role.value}, Salão ID: {prof.salon_id}, Ativo: {prof.is_active}")
        
        db.close()
        
    except Exception as e:
        print(f"❌ Erro ao listar dados: {e}")


def main():
    """Função principal"""
    print("=" * 60)
    print("🧪 TESTE DE CONEXÃO COM BANCO DE DADOS")
    print("=" * 60)
    
    if not test_connection():
        return
    
    if not check_tables():
        return
    
    create_test_data()
    list_all_data()
    
    print("\n" + "=" * 60)
    print("✅ Todos os testes concluídos!")
    print("=" * 60)


if __name__ == "__main__":
    main()