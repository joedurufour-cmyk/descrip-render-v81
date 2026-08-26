# DESCRIPENGINE V8.2 — Deploy en Render.com

## 1. GitHub (ya configurado)

Repo: `https://github.com/joedurufour-cmyk/descrip-render-v81`

Auto-deploy: Cada push a `main` activa deploy en Render.

## 2. Variables de Entorno (requeridas)

En el dashboard de Render → tu servicio → Environment:

| Variable | Valor |
|----------|-------|
| `GEMINI_API_KEY` | (configurar en Render dashboard) |
| `GEMINI_MODEL` | `gemini-3.7-flash` |

## 3. Configuración del Servicio

- **Runtime:** Python 3
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`

## 4. Endpoints disponibles

| Endpoint | Método | Descripción |
|----------|--------|-------------|
| `/health` | GET | Estado del servicio |
| `/generate` | POST | Legacy (compatible APK V8.1) |
| `/v2/vision` | POST | Análisis de imagen puro |
| `/v2/generate` | POST | Generación V2 completa |
| `/v2/perfiles` | GET | Tabla de perfiles estéticos |

## 5. Probar deploy

```bash
curl https://TU-URL.onrender.com/health
```

Respuesta esperada:
```json
{"status": "ok", "version": "2.0.0", "motor": "mj_engine_v2.0"}
```

## 6. APK Frontend V8.2

El APK se compila desde `/root/.openclaw/workspace/descrip-engine-apk/`

Package ID: `app.descrip.engine.v82`

---

**Nota:** Plan gratuito de Render "duerme" después de 15 min inactivo. Para uso constante: plan Standard ($7/mes).
