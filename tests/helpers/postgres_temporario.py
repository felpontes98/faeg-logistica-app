"""Teste opcional com PostgreSQL descartável. Não aceita URL nem cluster existente."""
from pathlib import Path
import os
import secrets
import shutil
import socket
import subprocess
import tempfile


def executar(*, migracao=False):
    os.environ["DATABASE_URL"] = "sqlite:///:memory:"
    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    import pytest
    from sqlalchemy import URL, create_engine

    pg = Path(os.environ["FAEG_PG_BIN"]) if "FAEG_PG_BIN" in os.environ else Path(
        shutil.which("initdb") or "initdb").resolve().parent
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    with tempfile.TemporaryDirectory(prefix="faeg-teste-pg-") as pasta:
        raiz = Path(pasta).resolve()
        dados, chave = raiz / "dados", raiz / "senha"
        senha = secrets.token_hex(24)
        chave.write_text(senha, encoding="ascii")
        env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
        def rodar(programa, *args):
            exe = pg / (programa + (".exe" if os.name == "nt" else ""))
            subprocess.run([exe, "-D", dados, *args], check=True, timeout=45,
                           creationflags=flags, env=env, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)

        rodar("initdb", "-U", "ensaio", "-A", "scram-sha-256", "--pwfile=" + str(chave),
              "--locale=C", "-E", "UTF8", "--no-sync")
        chave.unlink()
        if migracao:
            # Certificado efêmero. Não instalar no Windows nem reutilizar chaves.
            openssl = os.environ.get("FAEG_OPENSSL") or shutil.which("openssl")
            if not openssl:
                raise RuntimeError("O ensaio TLS exige OpenSSL no PATH ou em FAEG_OPENSSL.")
            subprocess.run([openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                            "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
                            "-keyout", "server.key", "-out", "server.crt"],
                           cwd=dados, check=True, timeout=30, creationflags=flags, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            (dados / "server.key").chmod(0o600)
            with (dados / "postgresql.conf").open("a", encoding="utf8") as conf:
                conf.write("\nssl = on\n")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            porta = sock.getsockname()[1]
        motor = create_engine(URL.create("postgresql+psycopg", username="ensaio", password=senha,
                                         host="127.0.0.1", port=porta, database="postgres"))
        class BancoTeste:
            def pytest_configure(self, config):
                config.faeg_teste_pg = motor

        try:
            rodar("pg_ctl", "-w", "-t", "30", "-l", raiz / "log",
                  "-o", f"-h 127.0.0.1 -p {porta}", "start")
            with motor.connect() as conn:
                assert Path(conn.exec_driver_sql("SHOW data_directory").scalar_one()).resolve() == dados
                print("PostgreSQL", conn.exec_driver_sql("SHOW server_version").scalar_one(),
                      "temporário em loopback. Diretório conferido.", flush=True)
            if migracao:
                return pytest.main(["-q", "-p", "no:cacheprovider", "--tb=short",
                                    "tests/helpers/migracao_postgres.py"], plugins=[BancoTeste()])
            return pytest.main(["-q", "-p", "no:cacheprovider", "--tb=short",
                                "tests/test_gravacao.py", "tests/test_controles_financeiros.py", "tests/test_recebimento_conjunto.py",
                                "tests/test_conferencia_operacional.py", "tests/test_relatorios_p2.py",
                                "tests/test_recuperacao_painel.py", "tests/test_datas_gravacoes.py",
                                "tests/test_p0_gravacoes.py", "tests/test_p1_operacao.py",
                                "tests/helpers/contrato_postgres.py"],
                               plugins=[BancoTeste()])
        finally:
            motor.dispose()
            if (dados / "postmaster.pid").exists():
                rodar("pg_ctl", "-w", "-m", "fast", "stop")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    raise SystemExit(executar(migracao="--migracao" in sys.argv[1:]))
