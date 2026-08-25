# DESCRIPENGINE V8.1 — Deploy en Render.com

## 1. Subir a GitHub (o subir directo a Render)

Opción A — Git:
```bash
cd descrip-render-v8.1
git init
git add .
git commit -m "v1.0"
# Crear repo en GitHub y push
```

Opción B — Subir ZIP a Render (manual)

## 2. Crear servicio en Render.com

1. Ve a https://dashboard.render.com
2. New → Web Service
3. Conecta tu repo de GitHub o sube el ZIP
4. Configura:
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`

## 3. Variables de Entorno

En el dashboard de Render, agrega:

| Variable | Valor |
|----------|-------|
| `GEMINI_API_KEY` | Tu API key de Google Gemini |
| `GEMINI_MODEL` | `gemini-2.0-flash-exp` |

Obtén tu API key en: https://aistudio.google.com/app/apikey

## 4. URL del Backend

Una vez deployado, Render te dará una URL como:
```
https://descrip-render-v81.onrender.com
```

## 5. Probar

```bash
curl https://TU-URL.onrender.com/health
```

Debe responder:
```json
{"status": "ok", "version": "1.0.0", "model": "gemini-2.0-flash-exp"}
```

## 6. Configurar APK

En la app, ve a la pestaña **Config** e ingresa la URL del backend.

---

**Nota:** El plan gratuito de Render "duerme" después de 15 min de inactividad. Para uso constante, usa el plan Standard ($7/mes).
