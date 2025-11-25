# app.py (cliente)
import os
import requests
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    make_response,
)
from datetime import datetime, timedelta
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from dotenv import load_dotenv

from api_client import (
    ServiceAPIError,
    login_usuario,
    listar_empresas,
    listar_ubicaciones,
    listar_responsables,
    listar_equipos,
    listar_usuarios,
    obtener_usuario,
    crear_usuario,
    actualizar_usuario,
    eliminar_usuario,
    solicitar_reset_password,
    validar_reset_token,
    resetear_password,
    crear_empresa,
    actualizar_empresa,
    eliminar_empresa,
    crear_ubicacion,
    actualizar_ubicacion,
    eliminar_ubicacion,
    crear_responsable,
    actualizar_responsable,
    eliminar_responsable,
    obtener_equipo,
    crear_equipo,
    actualizar_equipo,
    eliminar_equipo,
    obtener_enums_equipos,   
    obtener_enums_usuarios,  
    subir_archivo,           
)



load_dotenv()


def create_app():
    app = Flask(__name__)

    # URL base de la App1 (capa de servicios) para armar links de documentos
    APP1_URL = os.getenv("APP1_URL", "http://127.0.0.1:5000")
    app.jinja_env.globals["APP1_URL"] = APP1_URL


    # =====================
    # Configuración Flask (sesión por defecto)
    # =====================
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-app2")

    # =====================
    # Config reCAPTCHA v3
    # =====================
    app.config["RECAPTCHA_SITE_KEY"] = os.getenv("RECAPTCHA_SITE_KEY", "")
    app.config["RECAPTCHA_SECRET_KEY"] = os.getenv("RECAPTCHA_SECRET_KEY", "")

    # Exponer el site key a las plantillas Jinja
    app.jinja_env.globals["RECAPTCHA_SITE_KEY"] = app.config["RECAPTCHA_SITE_KEY"]

    # =====================
    # Helpers de sesión
    # =====================
    def is_logged_in() -> bool:
        return "user" in session

    def current_user():
        return session.get("user")

    def is_admin() -> bool:
        user = current_user() or {}
        return user.get("rol") == "admin"

    app.jinja_env.globals["current_user"] = current_user
    app.jinja_env.globals["is_logged_in"] = is_logged_in
    app.jinja_env.globals["is_admin"] = is_admin

    def login_required(view_func):
        from functools import wraps

        @wraps(view_func)
        def wrapper(*args, **kwargs):
            if not is_logged_in():
                flash("Debes iniciar sesión primero.", "warning")
                return redirect(url_for("login"))
            return view_func(*args, **kwargs)

        return wrapper

    def admin_required(view_func):
        from functools import wraps

        @wraps(view_func)
        def wrapper(*args, **kwargs):
            if not is_logged_in():
                flash("Debes iniciar sesión primero.", "warning")
                return redirect(url_for("login"))

            user = current_user() or {}
            if user.get("rol") != "admin":
                flash("No tienes permisos para acceder a esta sección.", "danger")
                return redirect(url_for("dashboard"))

            return view_func(*args, **kwargs)

        return wrapper

    app.jinja_env.globals["current_user"] = current_user
    app.jinja_env.globals["is_logged_in"] = is_logged_in

    # =====================
    # Helper reCAPTCHA v3
    # =====================
    def verify_recaptcha(
        token: str,
        remote_ip: str | None = None,
        expected_action: str | None = None,
        min_score: float = 0.5,
    ) -> bool:
        """
        Valida el token de reCAPTCHA v3 contra la API de Google.

        Retorna True si:
          - success == True
          - score >= min_score
          - (si expected_action está definido) action == expected_action

        Además, guarda en session["last_recaptcha"] un resumen del resultado
        para mostrarlo en el dashboard (con fines académicos).
        """
        secret = app.config.get("RECAPTCHA_SECRET_KEY", "")
        if not secret:
            # Si no hay secreto configurado, por seguridad bloqueamos
            return False

        try:
            payload = {
                "secret": secret,
                "response": token,
            }
            if remote_ip:
                payload["remoteip"] = remote_ip

            r = requests.post(
                "https://www.google.com/recaptcha/api/siteverify",
                data=payload,
                timeout=5,
            )
            data = r.json()

            success = bool(data.get("success"))
            score = float(data.get("score", 0.0))
            action = data.get("action", "")

            # Fecha/hora en UTC
            now_utc = datetime.utcnow()
            # Hora Colombia (UTC-5)
            now_co = now_utc - timedelta(hours=5)

            # Estructura que vamos a guardar para el dashboard
            result = {
                "success": success,
                "score": score,
                "action": action,
                "expected_action": expected_action,
                "min_score": min_score,
                "remote_ip": remote_ip,
                "checked_at_utc": now_utc.isoformat() + "Z",
                "checked_at_co": now_co.strftime("%d/%m/%Y %H:%M"),
            }

            # Evaluamos las condiciones
            passed = True
            if not success:
                passed = False
            elif expected_action and action != expected_action:
                passed = False
            elif score < min_score:
                passed = False

            result["passed"] = passed

            # Guardamos el último resultado en sesión
            session["last_recaptcha"] = result

            return passed
        except Exception:
            # En caso de error con Google, mejor bloquear
            return False

    # Hacemos disponible el helper en el ámbito de la app si lo queremos usar en otros sitios
    app.verify_recaptcha = verify_recaptcha

    # =====================
    # Evitar cache del navegador (para botón atrás)
    # =====================
    @app.after_request
    def add_no_cache_headers(response):
        """
        Fuerza al navegador a no cachear las páginas,
        evitando que se vean vistas restringidas al usar 'atrás'
        después de cerrar sesión.
        """
        response.headers["Cache-Control"] = (
            "no-store, no-cache, must-revalidate, max-age=0"
        )
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response

    # =====================
    # Rutas
    # =====================

    @app.route("/")
    def index():
        if not is_logged_in():
            return redirect(url_for("login"))
        return redirect(url_for("dashboard"))

    # -----------------------------
    # LOGIN
    # -----------------------------
    @app.route("/login", methods=["GET", "POST"])
    def login():
        # Si ya hay sesión y el usuario intenta ir al login (por atrás o directo),
        # lo mandamos al dashboard
        if is_logged_in():
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "").strip()
            recaptcha_token = request.form.get("g-recaptcha-response", "").strip()

            if not username or not password:
                flash("Usuario y contraseña son obligatorios.", "danger")
                return redirect(url_for("login"))

            # ==============================
            # Validar reCAPTCHA v3 primero
            # ==============================
            if not recaptcha_token:
                flash("No se pudo verificar reCAPTCHA. Inténtalo de nuevo.", "danger")
                return redirect(url_for("login"))

            if not app.verify_recaptcha(
                recaptcha_token, request.remote_addr, expected_action="login"
            ):
                flash(
                    "No se pudo validar que eres un usuario legítimo (reCAPTCHA). "
                    "Por favor inténtalo nuevamente.",
                    "danger",
                )
                return redirect(url_for("login"))

            # Si reCAPTCHA pasa, seguimos con el login normal
            try:
                user_data = login_usuario(username, password)
                session["user"] = user_data  # dict retornado por la API
                flash(
                    f"Bienvenido, {user_data.get('nombre_completo', username)}",
                    "success",
                )
                return redirect(url_for("dashboard"))
            except ServiceAPIError as e:
                flash(str(e), "danger")
            except Exception as e:
                flash(f"Error inesperado: {e}", "danger")

        # GET
        return render_template("login.html")

    @app.route("/logout")
    def logout():
        # Limpia la sesión
        session.clear()
        flash("Sesión cerrada correctamente.", "info")
        return redirect(url_for("login"))

    # =====================
    # Olvidé mi contraseña ( con API)
    # =====================

    @app.route("/forgot-password", methods=["GET", "POST"])
    def forgot_password():
        """
        Paso 1: el usuario ingresa su username o email.
        Pedimos a la API que genere un token real y lo usamos
        para armar el enlace (que mostramos en modo demo).
        """
        if request.method == "POST":
            identifier = request.form.get("identifier", "").strip()
            recaptcha_token = request.form.get("g-recaptcha-response", "").strip()

            if not identifier:
                flash("Debes ingresar tu usuario o correo.", "danger")
                return redirect(url_for("forgot_password"))

            # ==============================
            # Validar reCAPTCHA v3
            # ==============================
            if not recaptcha_token:
                flash("No se pudo verificar reCAPTCHA. Inténtalo de nuevo.", "danger")
                return redirect(url_for("forgot_password"))

            if not app.verify_recaptcha(
                recaptcha_token,
                request.remote_addr,
                expected_action="forgot_password",
            ):
                flash(
                    "No se pudo validar que eres un usuario legítimo (reCAPTCHA). "
                    "Por favor inténtalo nuevamente.",
                    "danger",
                )
                return redirect(url_for("forgot_password"))

            # Si reCAPTCHA pasa, seguimos con la lógica normal
            try:
                data = solicitar_reset_password(identifier)
                token = data.get("token")
                expires_at = data.get("expires_at")

                session["reset_preview"] = {
                    "identifier": identifier,
                    "token": token,
                    "expires_at": expires_at,
                }
                return redirect(url_for("forgot_password_preview"))
            except ServiceAPIError as e:
                flash(str(e), "danger")
            except Exception as e:
                flash(f"Error inesperado: {e}", "danger")

        return render_template("forgot_password.html")

    @app.route("/forgot-password/preview")
    def forgot_password_preview():
        """
        Muestra una especie de 'correo' local con el enlace real
        usando el token generado por la API.
        """
        info = session.get("reset_preview")
        if not info:
            flash("No hay una solicitud de restablecimiento en curso.", "warning")
            return redirect(url_for("forgot_password"))

        reset_link = url_for("reset_password", token=info["token"], _external=True)
        return render_template(
            "forgot_password_preview.html",
            identifier=info["identifier"],
            reset_link=reset_link,
            expires_at=info.get("expires_at"),
        )

    @app.route("/reset-password/<token>", methods=["GET", "POST"])
    def reset_password(token):
        """
        Paso 2: el usuario abre el enlace /reset-password/<token>
        Validamos el token contra la API y permitimos cambiar la contraseña.
        """
        token = (token or "").strip()
        if not token:
            flash("Token inválido.", "danger")
            return redirect(url_for("login"))

        if request.method == "GET":
            try:
                validar_reset_token(token)
            except ServiceAPIError as e:
                flash(str(e), "danger")
                return redirect(url_for("login"))
            except Exception as e:
                flash(f"Error inesperado: {e}", "danger")
                return redirect(url_for("login"))

            return render_template("reset_password.html", token=token)

        # POST: cambiar contraseña
        password = request.form.get("password", "").strip()
        confirm = request.form.get("password_confirm", "").strip()

        if not password or not confirm:
            flash("Debes ingresar y confirmar la nueva contraseña.", "danger")
            return redirect(url_for("reset_password", token=token))

        if password != confirm:
            flash("Las contraseñas no coinciden.", "danger")
            return redirect(url_for("reset_password", token=token))

        try:
            resetear_password(token, password)
            flash(
                "Contraseña actualizada correctamente. Ahora puedes iniciar sesión.",
                "success",
            )
            session.pop("reset_preview", None)
            return redirect(url_for("login"))
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("reset_password", token=token))

    # -----------------------------
    # DASHBOARD
    # -----------------------------
    @app.route("/dashboard")
    @login_required
    def dashboard():
        """
        Vista principal: muestra algunos totales básicos consumiendo la API.
        """
        try:
            empresas = listar_empresas()
            ubicaciones = listar_ubicaciones()
            responsables = listar_responsables()
            equipos = listar_equipos()
            # resumen de usuarios en dashboard
            usuarios = []
            try:
                usuarios = listar_usuarios()
            except ServiceAPIError:
                usuarios = []
        except ServiceAPIError as e:
            flash(str(e), "danger")
            empresas = ubicaciones = responsables = equipos = []
            usuarios = []

        # Última verificación reCAPTCHA de esta sesión (para mostrar en dashboard)
        recaptcha_info = session.get("last_recaptcha")

        return render_template(
            "dashboard.html",
            empresas=empresas,
            ubicaciones=ubicaciones,
            responsables=responsables,
            equipos=equipos,
            usuarios=usuarios,
            recaptcha_info=recaptcha_info,
        )
        

    # -----------------------------
    # EMPRESAS (vista + CRUD)
    # -----------------------------
    @app.route("/empresas")
    @login_required
    def empresas_view():
        q = request.args.get("q", "").strip()
        try:
            empresas = listar_empresas(q=q)
        except ServiceAPIError as e:
            flash(str(e), "danger")
            empresas = []
        return render_template("empresas.html", empresas=empresas, q=q)

    @app.route("/empresas/new", methods=["POST"])
    @login_required
    @admin_required
    def empresas_create():
        nit = request.form.get("nit", "").strip()
        nombre = request.form.get("nombre", "").strip()
        telefono = request.form.get("telefono", "").strip() or None
        email = request.form.get("email", "").strip() or None
        direccion = request.form.get("direccion", "").strip() or None
        contacto_principal = (
            request.form.get("contacto_principal", "").strip() or None
        )
        activo = bool(request.form.get("activo", "on") == "on")

        if not nit or not nombre:
            flash("NIT y nombre son obligatorios.", "danger")
            return redirect(url_for("empresas_view"))

        try:
            crear_empresa(
                {
                    "nit": nit,
                    "nombre": nombre,
                    "telefono": telefono,
                    "email": email,
                    "direccion": direccion,
                    "contacto_principal": contacto_principal,
                    "activo": activo,
                }
            )
            flash("Empresa creada correctamente.", "success")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("empresas_view"))

    @app.route("/empresas/<int:eid>/edit", methods=["POST"])
    @login_required
    @admin_required
    def empresas_edit(eid):
        data = {}
        for field in ["nit", "nombre", "telefono", "email", "direccion", "contacto_principal"]:
            if field in request.form:
                val = request.form.get(field, "").strip()
                data[field] = val or None

        # checkbox de activo
        data["activo"] = bool(request.form.get("activo", "off") == "on")

        try:
            actualizar_empresa(eid, data)
            flash("Empresa actualizada correctamente.", "success")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("empresas_view"))

    @app.route("/empresas/<int:eid>/delete", methods=["POST"])
    @login_required
    @admin_required
    def empresas_delete(eid):
        try:
            eliminar_empresa(eid)
            flash("Empresa eliminada correctamente.", "info")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("empresas_view"))

    # -----------------------------
    # UBICACIONES (vista + CRUD)
    # -----------------------------
    @app.route("/ubicaciones")
    @login_required
    def ubicaciones_view():
        q = request.args.get("q", "").strip()
        try:
            ubicaciones = listar_ubicaciones(q=q)
        except ServiceAPIError as e:
            flash(str(e), "danger")
            ubicaciones = []
        return render_template("ubicaciones.html", ubicaciones=ubicaciones, q=q)

    @app.route("/ubicaciones/new", methods=["POST"])
    @login_required
    @admin_required
    def ubicaciones_create():
        codigo = request.form.get("codigo", "").strip()
        nombre = request.form.get("nombre", "").strip()
        descripcion = request.form.get("descripcion", "").strip() or None
        activo = bool(request.form.get("activo", "on") == "on")

        if not codigo or not nombre:
            flash("Código y nombre son obligatorios.", "danger")
            return redirect(url_for("ubicaciones_view"))

        try:
            crear_ubicacion(
                {
                    "codigo": codigo,
                    "nombre": nombre,
                    "descripcion": descripcion,
                    "activo": activo,
                }
            )
            flash("Ubicación creada correctamente.", "success")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("ubicaciones_view"))

    @app.route("/ubicaciones/<int:uid>/edit", methods=["POST"])
    @login_required
    @admin_required
    def ubicaciones_edit(uid):
        data = {}
        for field in ["codigo", "nombre", "descripcion"]:
            if field in request.form:
                val = request.form.get(field, "").strip()
                data[field] = val or None

        data["activo"] = bool(request.form.get("activo", "off") == "on")

        try:
            actualizar_ubicacion(uid, data)
            flash("Ubicación actualizada correctamente.", "success")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("ubicaciones_view"))

    @app.route("/ubicaciones/<int:uid>/delete", methods=["POST"])
    @login_required
    @admin_required
    def ubicaciones_delete(uid):
        try:
            eliminar_ubicacion(uid)
            flash("Ubicación eliminada correctamente.", "info")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("ubicaciones_view"))

    # -----------------------------
    # RESPONSABLES DE ENTREGA (vista + CRUD)
    # -----------------------------
    @app.route("/responsables")
    @login_required
    def responsables_view():
        q = request.args.get("q", "").strip()
        documento = request.args.get("documento", "").strip()
        try:
            responsables = listar_responsables(q=q, documento=documento)
            empresas = listar_empresas()
        except ServiceAPIError as e:
            flash(str(e), "danger")
            responsables = []
            empresas = []
        return render_template(
            "responsables.html",
            responsables=responsables,
            empresas=empresas,
            q=q,
            documento=documento,
        )

    @app.route("/responsables/new", methods=["POST"])
    @login_required
    @admin_required
    def responsables_create():
        documento = request.form.get("documento", "").strip()
        nombre = request.form.get("nombre", "").strip()
        telefono = request.form.get("telefono", "").strip() or None
        email = request.form.get("email", "").strip() or None
        empresa_id = request.form.get("empresa_id", "").strip()
        observaciones = request.form.get("observaciones", "").strip() or None
        activo = bool(request.form.get("activo", "on") == "on")

        if not documento or not nombre or not empresa_id:
            flash("Documento, nombre y empresa son obligatorios.", "danger")
            return redirect(url_for("responsables_view"))

        try:
            crear_responsable(
                {
                    "documento": documento,
                    "nombre": nombre,
                    "telefono": telefono,
                    "email": email,
                    "empresa_id": int(empresa_id),
                    "activo": activo,
                    "observaciones": observaciones,
                }
            )
            flash("Responsable creado correctamente.", "success")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("responsables_view"))

    @app.route("/responsables/<int:rid>/edit", methods=["POST"])
    @login_required
    @admin_required
    def responsables_edit(rid):
        data: dict = {}

        if "documento" in request.form:
            data["documento"] = request.form.get("documento", "").strip()

        if "empresa_id" in request.form:
            empresa_id = request.form.get("empresa_id", "").strip()
            if empresa_id:
                data["empresa_id"] = int(empresa_id)

        for field in ["nombre", "telefono", "email", "observaciones"]:
            if field in request.form:
                val = request.form.get(field, "").strip()
                data[field] = val or None

        data["activo"] = bool(request.form.get("activo", "off") == "on")

        try:
            actualizar_responsable(rid, data)
            flash("Responsable actualizado correctamente.", "success")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("responsables_view"))

    @app.route("/responsables/<int:rid>/delete", methods=["POST"])
    @login_required
    @admin_required
    def responsables_delete(rid):
        try:
            eliminar_responsable(rid)
            flash("Responsable eliminado correctamente.", "info")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("responsables_view"))

    # -----------------------------
    # EQUIPOS (vista + CRUD)
    # -----------------------------
    @app.route("/equipos")
    @login_required
    def equipos_view():
        tipo = request.args.get("tipo", "").strip().lower()
        estado = request.args.get("estado", "").strip().lower()
        texto = request.args.get("q", "").strip()

        try:
            equipos = listar_equipos(tipo=tipo, estado=estado, texto=texto)
            empresas = listar_empresas()
            ubicaciones = listar_ubicaciones()
            responsables = listar_responsables()
            usuarios = listar_usuarios()

            meta_equipos = obtener_enums_equipos()
            equipo_tipos = meta_equipos.get("tipos", [])
            equipo_categorias = meta_equipos.get("categorias", [])
            equipo_estados = meta_equipos.get("estados", [])
            equipo_condiciones = meta_equipos.get("condiciones", [])
        except ServiceAPIError as e:
            flash(str(e), "danger")
            equipos = []
            empresas = []
            ubicaciones = []
            responsables = []
            usuarios = []
            equipo_tipos = []
            equipo_categorias = []
            equipo_estados = []
            equipo_condiciones = []

        return render_template(
            "equipos.html",
            equipos=equipos,
            empresas=empresas,
            ubicaciones=ubicaciones,
            responsables=responsables,
            usuarios=usuarios,
            tipo=tipo,
            estado=estado,
            q=texto,
            equipo_tipos=equipo_tipos,
            equipo_categorias=equipo_categorias,
            equipo_estados=equipo_estados,
            equipo_condiciones=equipo_condiciones,
        )



    @app.route("/equipos/new", methods=["POST"])
    @login_required
    def equipos_create():
        # usuario que registra = usuario actual en sesión
        user = current_user() or {}

        # Solo permitimos crear a admin o user (por si en el futuro hay otros roles)
        if user.get("rol") not in ("admin", "user"):
            flash("No tienes permisos para crear equipos.", "danger")
            return redirect(url_for("equipos_view"))

        tipo = (request.form.get("tipo", "") or "").strip().lower()
        categoria = (request.form.get("categoria", "") or "").strip().lower()
        empresa_id = request.form.get("empresa_id", "").strip()
        responsable_id = request.form.get("responsable_entrega_id", "").strip()
        ubicacion_id = request.form.get("ubicacion_id", "").strip()

        # usuario que registra = usuario actual en sesión
        registrado_por_id = user.get("id")

        marca = request.form.get("marca", "").strip() or None
        modelo = request.form.get("modelo", "").strip() or None
        serie = request.form.get("serie", "").strip() or None
        descripcion = request.form.get("descripcion", "").strip() or None

        # Documento de ingreso: texto + archivo opcional
        doc_ingreso = request.form.get("doc_ingreso", "").strip() or None
        doc_file = request.files.get("doc_ingreso_file")

        if doc_file and doc_file.filename:
            try:
                upload_info = subir_archivo(doc_file)
                doc_ingreso = (
                    upload_info.get("file")
                    or upload_info.get("url")
                    or upload_info.get("filename")
                    or doc_ingreso
                )
            except ServiceAPIError as e:
                flash(f"No se pudo subir el documento de ingreso: {e}", "warning")

        estado = (request.form.get("estado") or "ingresado").strip().lower()
        condicion = (request.form.get("condicion") or "desconocido").strip().lower()

        observaciones = request.form.get("observaciones", "").strip() or None

        usuario_autoriza_id = request.form.get("usuario_autoriza_id", "").strip()
        usuario_autoriza_id = int(usuario_autoriza_id) if usuario_autoriza_id else None

        if not all([tipo, categoria, empresa_id, responsable_id, ubicacion_id, registrado_por_id]):
            flash(
                "Tipo, categoría, empresa, responsable, ubicación y usuario que registra son obligatorios.",
                "danger",
            )
            return redirect(url_for("equipos_view"))

        try:
            crear_equipo(
                {
                    "tipo": tipo,
                    "categoria": categoria,
                    "marca": marca,
                    "modelo": modelo,
                    "serie": serie,
                    "descripcion": descripcion,
                    "doc_ingreso": doc_ingreso,
                    "empresa_id": int(empresa_id),
                    "responsable_entrega_id": int(responsable_id),
                    "ubicacion_id": int(ubicacion_id),
                    "usuario_autoriza_id": usuario_autoriza_id,
                    "registrado_por_id": int(registrado_por_id),
                    "estado": estado,
                    "condicion": condicion,
                    "observaciones": observaciones,
                }
            )
            flash("Equipo creado correctamente.", "success")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("equipos_view"))




    @app.route("/equipos/<int:eid>/edit", methods=["POST"])
    @login_required
    @admin_required
    def equipos_edit(eid):
        data: dict = {}

        # Campos de texto / enums
        for field in [
            "tipo",
            "categoria",
            "marca",
            "modelo",
            "serie",
            "descripcion",
            "doc_ingreso",
            "estado",
            "condicion",
            "observaciones",
        ]:
            if field in request.form:
                val = request.form.get(field, "").strip()
                # Normalizar enums a minúsculas
                if field in ("tipo", "categoria", "estado", "condicion") and val:
                    val = val.lower()
                data[field] = val or None

        #  Si viene un archivo nuevo, lo subimos y reemplazamos doc_ingreso
        doc_file = request.files.get("doc_ingreso_file")
        if doc_file and doc_file.filename:
            try:
                upload_info = subir_archivo(doc_file)
                data["doc_ingreso"] = (
                    upload_info.get("file")
                    or upload_info.get("url")
                    or upload_info.get("filename")
                    or data.get("doc_ingreso")
                )
            except ServiceAPIError as e:
                flash(f"No se pudo subir el nuevo documento de ingreso: {e}", "warning")


        # IDs relacionales
        for field in [
            "empresa_id",
            "responsable_entrega_id",
            "ubicacion_id",
            "usuario_autoriza_id",
            "registrado_por_id",
        ]:
            if field in request.form:
                val = request.form.get(field, "").strip()
                if val:
                    data[field] = int(val)

        try:
            actualizar_equipo(eid, data)
            flash("Equipo actualizado correctamente.", "success")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("equipos_view"))



    @app.route("/equipos/<int:eid>/delete", methods=["POST"])
    @login_required
    @admin_required
    def equipos_delete(eid):
        try:
            eliminar_equipo(eid)
            flash("Equipo eliminado correctamente.", "info")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("equipos_view"))

    # -----------------------------
    # USUARIOS (CRUD desde cliente)
    # -----------------------------
    @app.route("/usuarios")
    @login_required
    @admin_required
    def usuarios_list():
        # Parámetros de búsqueda
        q = request.args.get("q", "").strip()
        rol = request.args.get("rol", "").strip()
        activo = request.args.get("activo", "").strip()

        try:
            usuarios = listar_usuarios()
            meta_usuarios = obtener_enums_usuarios()
            roles = meta_usuarios.get("roles", [])

            # Aplicar filtros en el cliente
            if q:
                q_lower = q.lower()
                usuarios = [
                    u
                    for u in usuarios
                    if q_lower in (u.get("username", "") or "").lower()
                    or q_lower in (u.get("nombre_completo", "") or "").lower()
                    or q_lower in (u.get("email", "") or "").lower()
                ]

            if rol:
                usuarios = [u for u in usuarios if u.get("rol") == rol]

            if activo:
                activo_bool = activo.lower() == "true" or activo == "1"
                usuarios = [u for u in usuarios if u.get("activo") == activo_bool]

        except ServiceAPIError as e:
            flash(str(e), "danger")
            usuarios = []
            roles = []

        return render_template(
            "usuarios_list.html",
            usuarios=usuarios,
            roles=roles,
            q=q,
            rol=rol,
            activo=activo,
        )


    @app.route("/usuarios/new", methods=["POST"])
    @login_required
    @admin_required
    def usuario_create():
        # Esta ruta solo se usa vía modal (POST)
        username = request.form.get("username", "").strip()
        nombre_completo = request.form.get("nombre_completo", "").strip()
        email = request.form.get("email", "").strip() or None
        password = request.form.get("password", "").strip()
        rol = request.form.get("rol", "user").strip()

        if not username or not nombre_completo or not password:
            flash("Usuario, nombre completo y contraseña son obligatorios.", "danger")
            return redirect(url_for("usuarios_list"))

        try:
            crear_usuario(
                {
                    "username": username,
                    "nombre_completo": nombre_completo,
                    "email": email,
                    "password": password,
                    "rol": rol,
                }
            )
            flash("Usuario creado correctamente.", "success")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("usuarios_list"))

    @app.route("/usuarios/<int:uid>/edit", methods=["POST"])
    @login_required
    @admin_required
    def usuario_edit(uid):
        # Esta ruta solo se usa vía modal (POST)
        username = request.form.get("username", "").strip()
        nombre_completo = request.form.get("nombre_completo", "").strip()
        email = request.form.get("email", "").strip() or None
        rol = request.form.get("rol", "user").strip()
        password = request.form.get("password", "").strip()

        data = {
            "username": username,
            "nombre_completo": nombre_completo,
            "email": email,
            "rol": rol,
        }
        if password:
            data["password"] = password

        try:
            actualizar_usuario(uid, data)
            flash("Usuario actualizado correctamente.", "success")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("usuarios_list"))

    @app.route("/usuarios/<int:uid>/delete", methods=["POST"])
    @login_required
    @admin_required
    def usuario_delete(uid):
        try:
            eliminar_usuario(uid)
            flash("Usuario eliminado correctamente.", "info")
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("usuarios_list"))

    # -----------------------------
    # PERFIL DE USUARIO (ver y editar para rol usuario)
    # -----------------------------
    @app.route("/perfil")
    @login_required
    def perfil_view():
        """
        Vista del perfil del usuario actual.
        Solo puede ver su propio perfil.
        """
        user = current_user()
        if not user:
            flash("No se pudo obtener la información del usuario.", "danger")
            return redirect(url_for("dashboard"))

        user_id = user.get("id")
        if not user_id:
            flash("No se pudo obtener el ID del usuario.", "danger")
            return redirect(url_for("dashboard"))

        try:
            usuario_data = obtener_usuario(user_id)
        except ServiceAPIError as e:
            flash(str(e), "danger")
            return redirect(url_for("dashboard"))
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")
            return redirect(url_for("dashboard"))

        return render_template("perfil_view.html", usuario=usuario_data)

    @app.route("/perfil/edit", methods=["GET", "POST"])
    @login_required
    def perfil_edit():
        """
        Editar perfil del usuario actual.
        Solo puede editar su propio perfil.
        Los usuarios con rol 'usuario' no pueden cambiar su rol.
        """
        user = current_user()
        if not user:
            flash("No se pudo obtener la información del usuario.", "danger")
            return redirect(url_for("dashboard"))

        user_id = user.get("id")
        if not user_id:
            flash("No se pudo obtener el ID del usuario.", "danger")
            return redirect(url_for("dashboard"))

        if request.method == "GET":
            try:
                usuario_data = obtener_usuario(user_id)
            except ServiceAPIError as e:
                flash(str(e), "danger")
                return redirect(url_for("perfil_view"))
            except Exception as e:
                flash(f"Error inesperado: {e}", "danger")
                return redirect(url_for("perfil_view"))

            return render_template("perfil_edit.html", usuario=usuario_data)

        # POST: actualizar perfil
        username = request.form.get("username", "").strip()
        nombre_completo = request.form.get("nombre_completo", "").strip()
        email = request.form.get("email", "").strip() or None
        password = request.form.get("password", "").strip()

        if not username or not nombre_completo:
            flash("Username y nombre completo son obligatorios.", "danger")
            return redirect(url_for("perfil_edit"))

        data = {
            "username": username,
            "nombre_completo": nombre_completo,
            "email": email,
        }

        # Solo incluir password si se proporcionó uno nuevo
        if password:
            data["password"] = password

        # Los usuarios con rol 'usuario' no pueden cambiar su rol
        # El rol se mantiene igual (no se incluye en data)

        try:
            actualizar_usuario(user_id, data)
            # Actualizar la sesión con los nuevos datos
            usuario_actualizado = obtener_usuario(user_id)
            session["user"] = usuario_actualizado
            flash("Perfil actualizado correctamente.", "success")
            return redirect(url_for("perfil_view"))
        except ServiceAPIError as e:
            flash(str(e), "danger")
        except Exception as e:
            flash(f"Error inesperado: {e}", "danger")

        return redirect(url_for("perfil_edit"))

    # -----------------------------
    # REPORTES (generación de PDF para admin)
    # -----------------------------
    @app.route("/reportes/generar")
    @login_required
    @admin_required
    def generar_reporte():
        """
        Genera un reporte en PDF con información del sistema.
        Solo accesible para administradores.
        """
        try:
            # Obtener datos del sistema
            empresas = listar_empresas()
            ubicaciones = listar_ubicaciones()
            responsables = listar_responsables()
            equipos = listar_equipos()
            usuarios = listar_usuarios()
        except ServiceAPIError as e:
            flash(f"Error al obtener datos para el reporte: {e}", "danger")
            return redirect(url_for("dashboard"))

        # Crear buffer para el PDF
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4)
        story = []

        # Estilos
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=18,
            textColor=colors.HexColor('#0d6efd'),
            spaceAfter=30,
            alignment=1,  # Centrado
        )
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#212529'),
            spaceAfter=12,
            spaceBefore=12,
        )
        normal_style = styles['Normal']

        # Título del reporte
        fecha_actual = datetime.now().strftime("%d/%m/%Y %H:%M")
        story.append(Paragraph("REPORTE DEL SISTEMA HSRT", title_style))
        story.append(Paragraph(f"Generado el: {fecha_actual}", normal_style))
        story.append(Spacer(1, 0.3 * inch))

        # Información del usuario que genera el reporte
        user = current_user()
        if user:
            story.append(Paragraph(f"<b>Generado por:</b> {user.get('nombre_completo', 'N/A')} ({user.get('username', 'N/A')})", normal_style))
            story.append(Spacer(1, 0.2 * inch))

        # Resumen general
        story.append(Paragraph("RESUMEN GENERAL", heading_style))
        resumen_data = [
            ['Categoría', 'Cantidad'],
            ['Empresas externas', str(len(empresas))],
            ['Ubicaciones', str(len(ubicaciones))],
            ['Responsables de entrega', str(len(responsables))],
            ['Equipos', str(len(equipos))],
            ['Usuarios', str(len(usuarios))],
        ]
        resumen_table = Table(resumen_data, colWidths=[4 * inch, 2 * inch])
        resumen_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0d6efd')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
        ]))
        story.append(resumen_table)
        story.append(Spacer(1, 0.3 * inch))
        story.append(PageBreak())

        # Sección de Usuarios
        story.append(Paragraph("USUARIOS DEL SISTEMA", heading_style))
        if usuarios:
            usuarios_data = [['ID', 'Username', 'Nombre Completo', 'Email', 'Rol', 'Estado']]
            for u in usuarios:
                usuarios_data.append([
                    str(u.get('id', 'N/A')),
                    u.get('username', 'N/A'),
                    u.get('nombre_completo', 'N/A'),
                    u.get('email', '—') or '—',
                    u.get('rol', 'N/A').upper(),
                    'Activo' if u.get('activo', False) else 'Inactivo',
                ])
            usuarios_table = Table(usuarios_data, colWidths=[0.5 * inch, 1.2 * inch, 2 * inch, 1.5 * inch, 0.8 * inch, 0.8 * inch])
            usuarios_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#dc3545')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
            ]))
            story.append(usuarios_table)
        else:
            story.append(Paragraph("No hay usuarios registrados.", normal_style))
        story.append(Spacer(1, 0.3 * inch))
        story.append(PageBreak())

        # Sección de Empresas
        story.append(Paragraph("EMPRESAS EXTERNAS", heading_style))
        if empresas:
            empresas_data = [['NIT', 'Nombre', 'Contacto', 'Teléfono', 'Email', 'Estado']]
            for e in empresas[:20]:  # Limitar a 20 para no hacer el PDF muy largo
                empresas_data.append([
                    e.get('nit', 'N/A'),
                    e.get('nombre', 'N/A')[:30],  # Limitar longitud
                    (e.get('contacto_principal', '—') or '—')[:20],
                    (e.get('telefono', '—') or '—'),
                    (e.get('email', '—') or '—')[:25],
                    'Activa' if e.get('activo', False) else 'Inactiva',
                ])
            if len(empresas) > 20:
                empresas_data.append(['...', f'Y {len(empresas) - 20} empresas más', '', '', '', ''])
            empresas_table = Table(empresas_data, colWidths=[1 * inch, 2 * inch, 1.2 * inch, 1 * inch, 1.5 * inch, 0.8 * inch])
            empresas_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#0d6efd')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
            ]))
            story.append(empresas_table)
        else:
            story.append(Paragraph("No hay empresas registradas.", normal_style))
        story.append(Spacer(1, 0.3 * inch))
        story.append(PageBreak())

        # Sección de Equipos
        story.append(Paragraph("EQUIPOS REGISTRADOS", heading_style))
        if equipos:
            equipos_data = [['ID', 'Tipo', 'Categoría', 'Marca', 'Modelo', 'Estado']]
            for eq in equipos[:30]:  # Limitar a 30
                equipos_data.append([
                    str(eq.get('id', 'N/A')),
                    (eq.get('tipo', 'N/A') or 'N/A')[:15],
                    (eq.get('categoria', 'N/A') or 'N/A')[:15],
                    (eq.get('marca', '—') or '—')[:15],
                    (eq.get('modelo', '—') or '—')[:15],
                    (eq.get('estado', 'N/A') or 'N/A')[:15],
                ])
            if len(equipos) > 30:
                equipos_data.append(['...', f'Y {len(equipos) - 30} equipos más', '', '', '', ''])
            equipos_table = Table(equipos_data, colWidths=[0.5 * inch, 1 * inch, 1 * inch, 1.2 * inch, 1.2 * inch, 1 * inch])
            equipos_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#198754')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.white),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
            ]))
            story.append(equipos_table)
        else:
            story.append(Paragraph("No hay equipos registrados.", normal_style))

        # Construir el PDF
        doc.build(story)
        buffer.seek(0)

        # Preparar respuesta
        response = make_response(buffer.getvalue())
        response.headers['Content-Type'] = 'application/pdf'
        response.headers['Content-Disposition'] = f'attachment; filename=reporte_hsrt_{datetime.now().strftime("%Y%m%d_%H%M%S")}.pdf'
        
        return response

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=5100, debug=True)
