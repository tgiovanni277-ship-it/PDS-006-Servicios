# api_client.py
import os
import requests
from dotenv import load_dotenv

load_dotenv()

APP1_URL = os.getenv("APP1_URL", "http://127.0.0.1:5000")


class ServiceAPIError(Exception):
    pass


def _url(path: str) -> str:
    return f"{APP1_URL.rstrip('/')}{path}"


# ==========================
# AUTENTICACIÓN / USUARIOS
# ==========================

def login_usuario(username: str, password: str) -> dict:
    """
    Llama a un endpoint de login en la capa de servicios.

    IMPORTANTE:
    Esto asume que en App1 tenemos el endpoint:
      POST /api/auth/login  -> { username, password }
    que responde 200 con datos del usuario  o 401.
    """
    resp = requests.post(
        _url("/api/auth/login"),
        json={"username": username, "password": password},
        timeout=10,
    )
    if resp.status_code == 200:
        return resp.json()
    elif resp.status_code == 401:
        raise ServiceAPIError("Credenciales inválidas")
    else:
        raise ServiceAPIError(f"Error en login: {resp.status_code} {resp.text}")


def solicitar_reset_password(identifier: str) -> dict:
    """
    Pide a la API que genere un token de reset para username o email.
    JSON: { "identifier": "admin" }
    """
    resp = requests.post(
        _url("/api/auth/request-reset"),
        json={"identifier": identifier},
        timeout=10,
    )
    if resp.status_code in (200, 201):
        return resp.json()
    raise ServiceAPIError(f"Error al solicitar reset: {resp.status_code} {resp.text}")


def validar_reset_token(token: str) -> dict:
    resp = requests.get(
        _url("/api/auth/validate-reset-token"),
        params={"token": token},
        timeout=10,
    )
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Token inválido o expirado: {resp.status_code} {resp.text}")


def resetear_password(token: str, new_password: str) -> dict:
    resp = requests.post(
        _url("/api/auth/reset-password"),
        json={"token": token, "password": new_password},
        timeout=10,
    )
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Error al restablecer contraseña: {resp.status_code} {resp.text}")


# ==========================
# USUARIOS (CRUD)
# ==========================

def listar_usuarios() -> list[dict]:
    resp = requests.get(_url("/api/usuarios"), timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Error al listar usuarios: {resp.status_code} {resp.text}")


def obtener_usuario(uid: int) -> dict:
    resp = requests.get(_url(f"/api/usuarios/{uid}"), timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Error al obtener usuario: {resp.status_code} {resp.text}")


def crear_usuario(data: dict) -> dict:
    """
    data = {
      "username": str,
      "nombre_completo": str,
      "email": str | None,
      "password": str,
      "rol": "admin" | "user"
    }
    """
    resp = requests.post(_url("/api/usuarios"), json=data, timeout=10)
    if resp.status_code in (200, 201):
        return resp.json()
    raise ServiceAPIError(f"Error al crear usuario: {resp.status_code} {resp.text}")


def actualizar_usuario(uid: int, data: dict) -> dict:
    resp = requests.put(_url(f"/api/usuarios/{uid}"), json=data, timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Error al actualizar usuario: {resp.status_code} {resp.text}")


def eliminar_usuario(uid: int) -> None:
    resp = requests.delete(_url(f"/api/usuarios/{uid}"), timeout=10)
    if resp.status_code in (200, 204):
        return
    if resp.status_code == 404:
        raise ServiceAPIError("Usuario no encontrado")
    raise ServiceAPIError(f"Error al eliminar usuario: {resp.status_code} {resp.text}")


# ==========================
# EMPRESAS
# ==========================

def listar_empresas(q: str = "") -> list[dict]:
    params = {}
    if q:
        params["q"] = q
    resp = requests.get(_url("/api/empresas"), params=params, timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Error al listar empresas: {resp.status_code} {resp.text}")


def crear_empresa(data: dict) -> dict:
    """
    data = {
      "nit": str,
      "nombre": str,
      "telefono": str | None,
      "email": str | None,
      "direccion": str | None,
      "contacto_principal": str | None,
      "activo": bool
    }
    """
    resp = requests.post(_url("/api/empresas"), json=data, timeout=10)
    if resp.status_code in (200, 201):
        return resp.json()
    raise ServiceAPIError(f"Error al crear empresa: {resp.status_code} {resp.text}")


def actualizar_empresa(eid: int, data: dict) -> dict:
    resp = requests.put(_url(f"/api/empresas/{eid}"), json=data, timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Error al actualizar empresa: {resp.status_code} {resp.text}")


def eliminar_empresa(eid: int) -> None:
    resp = requests.delete(_url(f"/api/empresas/{eid}"), timeout=10)
    if resp.status_code in (200, 204):
        return
    if resp.status_code == 404:
        raise ServiceAPIError("Empresa no encontrada")
    raise ServiceAPIError(f"Error al eliminar empresa: {resp.status_code} {resp.text}")


# ==========================
# UBICACIONES
# ==========================

def listar_ubicaciones(q: str = "") -> list[dict]:
    params = {}
    if q:
        params["q"] = q
    resp = requests.get(_url("/api/ubicaciones"), params=params, timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Error al listar ubicaciones: {resp.status_code} {resp.text}")


def crear_ubicacion(data: dict) -> dict:
    """
    data = {
      "codigo": str,
      "nombre": str,
      "descripcion": str | None,
      "activo": bool
    }
    """
    resp = requests.post(_url("/api/ubicaciones"), json=data, timeout=10)
    if resp.status_code in (200, 201):
        return resp.json()
    raise ServiceAPIError(f"Error al crear ubicación: {resp.status_code} {resp.text}")


def actualizar_ubicacion(uid: int, data: dict) -> dict:
    resp = requests.put(_url(f"/api/ubicaciones/{uid}"), json=data, timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Error al actualizar ubicación: {resp.status_code} {resp.text}")


def eliminar_ubicacion(uid: int) -> None:
    resp = requests.delete(_url(f"/api/ubicaciones/{uid}"), timeout=10)
    if resp.status_code in (200, 204):
        return
    if resp.status_code == 404:
        raise ServiceAPIError("Ubicación no encontrada")
    raise ServiceAPIError(f"Error al eliminar ubicación: {resp.status_code} {resp.text}")


# ==========================
# RESPONSABLES DE ENTREGA
# ==========================

def listar_responsables(q: str = "", documento: str = "") -> list[dict]:
    params = {}
    if q:
        params["q"] = q
    if documento:
        params["documento"] = documento
    resp = requests.get(_url("/api/responsables-entrega"), params=params, timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Error al listar responsables: {resp.status_code} {resp.text}")


def crear_responsable(data: dict) -> dict:
    """
    data = {
      "documento": str,
      "nombre": str,
      "telefono": str | None,
      "email": str | None,
      "empresa_id": int,
      "activo": bool,
      "observaciones": str | None
    }
    """
    resp = requests.post(_url("/api/responsables-entrega"), json=data, timeout=10)
    if resp.status_code in (200, 201):
        return resp.json()
    raise ServiceAPIError(f"Error al crear responsable: {resp.status_code} {resp.text}")


def actualizar_responsable(rid: int, data: dict) -> dict:
    resp = requests.put(_url(f"/api/responsables-entrega/{rid}"), json=data, timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Error al actualizar responsable: {resp.status_code} {resp.text}")


def eliminar_responsable(rid: int) -> None:
    resp = requests.delete(_url(f"/api/responsables-entrega/{rid}"), timeout=10)
    if resp.status_code in (200, 204):
        return
    if resp.status_code == 404:
        raise ServiceAPIError("Responsable no encontrado")
    raise ServiceAPIError(f"Error al eliminar responsable: {resp.status_code} {resp.text}")


# ==========================
# EQUIPOS
# ==========================

def listar_equipos(
    tipo: str = "",
    estado: str = "",
    texto: str = "",
    empresa_id: int | None = None,
    responsable_id: int | None = None,
    ubicacion_id: int | None = None,
    usuario_autoriza_id: int | None = None,
    registrado_por_id: int | None = None,
) -> list[dict]:
    params: dict = {}
    if tipo:
        params["tipo"] = tipo
    if estado:
        params["estado"] = estado
    if texto:
        params["q"] = texto
    if empresa_id:
        params["empresa_id"] = empresa_id
    if responsable_id:
        params["responsable_entrega_id"] = responsable_id
    if ubicacion_id:
        params["ubicacion_id"] = ubicacion_id
    if usuario_autoriza_id:
        params["usuario_autoriza_id"] = usuario_autoriza_id
    if registrado_por_id:
        params["registrado_por_id"] = registrado_por_id

    resp = requests.get(_url("/api/equipos"), params=params, timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Error al listar equipos: {resp.status_code} {resp.text}")


def obtener_equipo(eid: int) -> dict:
    resp = requests.get(_url(f"/api/equipos/{eid}"), timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Error al obtener equipo: {resp.status_code} {resp.text}")


def crear_equipo(data: dict) -> dict:
    """
    data esperado (mínimo):
    {
      "tipo": "tecnologico" | "biomedico",
      "categoria": "computo" | "impresion" | "red" | "biomedico" | "otro",
      "empresa_id": int,
      "responsable_entrega_id": int,
      "ubicacion_id": int,
      "registrado_por_id": int,
      ... campos opcionales ...
    }
    """
    resp = requests.post(_url("/api/equipos"), json=data, timeout=10)
    if resp.status_code in (200, 201):
        return resp.json()
    raise ServiceAPIError(f"Error al crear equipo: {resp.status_code} {resp.text}")


def actualizar_equipo(eid: int, data: dict) -> dict:
    resp = requests.put(_url(f"/api/equipos/{eid}"), json=data, timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(f"Error al actualizar equipo: {resp.status_code} {resp.text}")


def eliminar_equipo(eid: int) -> None:
    resp = requests.delete(_url(f"/api/equipos/{eid}"), timeout=10)
    if resp.status_code in (200, 204):
        return
    if resp.status_code == 404:
        raise ServiceAPIError("Equipo no encontrado")
    raise ServiceAPIError(f"Error al eliminar equipo: {resp.status_code} {resp.text}")


# ==========================
# METADATOS / ENUMS
# ==========================

def obtener_enums_equipos() -> dict:
    """
    Llama a /api/meta/equipos/enums para obtener:
      {
        "tipos": [...],
        "categorias": [...],
        "estados": [...],
        "condiciones": [...]
      }
    """
    resp = requests.get(_url("/api/meta/equipos/enums"), timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(
        f"Error al obtener enums de equipos: {resp.status_code} {resp.text}"
    )


def obtener_enums_usuarios() -> dict:
    """
    Llama a /api/meta/usuarios/enums para obtener:
      { "roles": [...] }
    """
    resp = requests.get(_url("/api/meta/usuarios/enums"), timeout=10)
    if resp.status_code == 200:
        return resp.json()
    raise ServiceAPIError(
        f"Error al obtener enums de usuarios: {resp.status_code} {resp.text}"
    )

# ==========================
# UPLOADS (ARCHIVOS)
# ==========================

def subir_archivo(file_storage) -> dict:
    """
    Sube un archivo al endpoint /api/upload de la capa de servicios (App1).

    Parám:
      - file_storage: objeto FileStorage de Flask (request.files['...'])

    Retorna:
      - dict con la respuesta del servicio. App1 responde algo tipo:
        {
          "ok": True,
          "file": "/uploads/20251117_123456_mi_archivo.pdf"
        }
    """
    if not file_storage or not file_storage.filename:
        raise ServiceAPIError("No se recibió archivo para subir.")

    files = {
        "file": (
            file_storage.filename,
            file_storage.stream,                # stream del archivo
            file_storage.mimetype or "application/octet-stream",
        )
    }

    # ruta al endpoint de upload
    resp = requests.post(_url("/api/upload"), files=files, timeout=30)
    if resp.status_code in (200, 201):
        return resp.json()

    raise ServiceAPIError(
        f"Error al subir archivo: {resp.status_code} {resp.text}"
    )
