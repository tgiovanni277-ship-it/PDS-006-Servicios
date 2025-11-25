# entrar al directorio
cd capa_servcios_apirest   (vamos a dejar este nuevo nombre para la carpeta)
cd app1_api_fullstack      (nombre de la carpeta con la que trabajamos todas las clases)

# Crear entorno y acceder
- crear el entorno
python -m venv .venv

# acceder al entorno
.venv\Scripts\Activate.ps1   

# Actualizar el pip install*
python.exe -m pip install --upgrade pip

# Instalar dependencias
pip install -r requirements.txt

# esto en caso de instalar manualmente con pip
pip freeze > requirements.txt