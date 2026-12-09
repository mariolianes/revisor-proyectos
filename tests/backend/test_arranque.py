"""Al arrancar, el programa deja creadas las carpetas de trabajo."""

from pathlib import Path

from backend.arranque import copiar_env_de_ejemplo, preparar_carpetas

RAIZ = Path(__file__).resolve().parents[2]


def _entorno(base: Path) -> dict[str, str]:
    return {
        "REVISOR_RAIZ_EXPEDIENTES": str(base / "CESUR_2026-2027"),
        "REVISOR_CARPETA_ENTREGAS": str(
            base / "CESUR_2026-2027" / "01_ENTRADA_TRABAJOS"
        ),
        "REVISOR_DATOS_LOCALES": str(base / "datos-locales"),
    }


def test_crea_la_estructura_entera_si_no_existe(tmp_path):
    mensajes = preparar_carpetas(RAIZ, _entorno(tmp_path))

    curso = tmp_path / "CESUR_2026-2027"
    assert (curso / "00_LISTADOS_ALUMNOS").is_dir()
    assert (curso / "02_EXPEDIENTES_ALUMNOS").is_dir()
    assert (curso / "01_ENTRADA_TRABAJOS" / "AND_ANDALUCIA" / "E01" / "PENDIENTES").is_dir()
    assert (curso / "01_ENTRADA_TRABAJOS" / "MUR_MURCIA" / "INCIDENCIAS").is_dir()
    assert (tmp_path / "datos-locales").is_dir()
    assert any("Preparadas" in m for m in mensajes)


def test_es_idempotente_y_no_toca_lo_que_ya_hay(tmp_path):
    preparar_carpetas(RAIZ, _entorno(tmp_path))
    trabajo = (
        tmp_path / "CESUR_2026-2027" / "01_ENTRADA_TRABAJOS" / "AND_ANDALUCIA"
        / "E01" / "PENDIENTES" / "AF023_E01.pdf"
    )
    trabajo.write_bytes(b"%PDF-1.4")

    assert preparar_carpetas(RAIZ, _entorno(tmp_path)) == []
    assert trabajo.read_bytes() == b"%PDF-1.4"


def test_nunca_crea_nada_dentro_del_repositorio():
    dentro = RAIZ / "carpeta_que_no_debe_existir"
    entorno = {
        "REVISOR_RAIZ_EXPEDIENTES": str(dentro),
        "REVISOR_CARPETA_ENTREGAS": str(dentro / "01_ENTRADA_TRABAJOS"),
        "REVISOR_DATOS_LOCALES": str(dentro / "datos"),
    }
    preparar_carpetas(RAIZ, entorno)
    assert not dentro.exists()


def test_copia_el_env_de_ejemplo_solo_si_falta(tmp_path):
    (tmp_path / ".env.example").write_text("OPENAI_API_KEY=\n", encoding="utf-8")
    assert copiar_env_de_ejemplo(tmp_path) is True
    assert (tmp_path / ".env").read_text(encoding="utf-8") == "OPENAI_API_KEY=\n"

    (tmp_path / ".env").write_text("OPENAI_API_KEY=la-del-docente\n", encoding="utf-8")
    assert copiar_env_de_ejemplo(tmp_path) is False
    assert "la-del-docente" in (tmp_path / ".env").read_text(encoding="utf-8")
