import os
import json
import base64
from typing import Optional
from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError
import google.generativeai as genai
from dotenv import load_dotenv

from models import TransformRequest, GenerationResponse
from prompt_builder import SYSTEM_PROMPT, build_transformation_instruction

load_dotenv()

app = FastAPI(
    title="DescripRender V8.1",
    description="Visual Preservation + Divergence Engine for Midjourney V8.1",
    version="1.0.0"
)

# CORS para permitir llamadas desde el APK
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configurar Gemini API
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    print("WARNING: GEMINI_API_KEY no configurada. El servicio no funcionará.")
else:
    genai.configure(api_key=GEMINI_API_KEY)

# Modelo Gemini con visión
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp")


@app.get("/health")
async def health_check():
    """Endpoint de salud para monitoreo."""
    return {
        "status": "ok",
        "version": "1.0.0",
        "model": MODEL_NAME,
        "gemini_configured": bool(GEMINI_API_KEY)
    }


@app.post("/generate", response_model=GenerationResponse)
async def generate_prompts(
    image: UploadFile = File(..., description="Imagen fuente (jpg/png/webp)"),
    transform_json: str = Form(..., description="JSON stringificado de TransformRequest")
):
    """
    Analiza una imagen y genera 5 prompts de Midjourney V8.1
    preservando la identidad semántica y aplicando transformación física.
    """
    # Validar request
    try:
        transform = TransformRequest.model_validate_json(transform_json)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))

    # Validar imagen
    allowed_types = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
    if image.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Formato no soportado: {image.content_type}. Usa jpg, png o webp."
        )

    # Leer imagen
    try:
        image_bytes = await image.read()
        if len(image_bytes) > 10 * 1024 * 1024:  # 10MB max
            raise HTTPException(status_code=413, detail="Imagen muy grande. Max 10MB.")
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error leyendo imagen: {str(e)}")

    # Preparar contenido para Gemini
    try:
        # Construir el prompt completo
        transformation_instruction = build_transformation_instruction({
            "physique": transform.physique.value,
            "packs": transform.packs,
            "low_waist": transform.low_waist,
            "feminine": transform.feminine,
            "pose_variation": transform.pose_variation,
            "lighting_drama": transform.lighting_drama
        })

        # Configurar modelo
        model = genai.GenerativeModel(
            model_name=MODEL_NAME,
            generation_config={
                "temperature": 0.7,
                "top_p": 0.95,
                "top_k": 40,
                "max_output_tokens": 8192,
                "response_mime_type": "application/json"
            }
        )

        # Preparar contenido multimodal
        image_part = {
            "mime_type": image.content_type or "image/jpeg",
            "data": image_bytes
        }

        # Enviar a Gemini
        response = model.generate_content([
            SYSTEM_PROMPT + "\n\n" + transformation_instruction,
            image_part
        ])

        # Parsear respuesta JSON
        try:
            result = json.loads(response.text)
        except json.JSONDecodeError:
            # Si no viene como JSON puro, intentar extraer de markdown
            text = response.text
            if "```json" in text:
                json_str = text.split("```json")[1].split("```")[0].strip()
            elif "```" in text:
                json_str = text.split("```")[1].split("```")[0].strip()
            else:
                # Buscar el primer { y último }
                start = text.find("{")
                end = text.rfind("}")
                if start != -1 and end != -1:
                    json_str = text[start:end+1]
                else:
                    raise ValueError("No se encontró JSON en la respuesta")
            result = json.loads(json_str)

        # Validar estructura mínima
        if "prompts" not in result:
            raise ValueError("La respuesta no contiene 'prompts'")

        # Mapear a nuestros modelos Pydantic
        from models import SourceAnalysis, GeneratedPrompt

        source_analysis = SourceAnalysis(**result.get("source_analysis", {}))

        prompts = []
        for p in result["prompts"]:
            prompts.append(GeneratedPrompt(**p))

        return GenerationResponse(
            source_analysis=source_analysis,
            locked_attributes=result.get("locked_attributes", []),
            mutable_attributes=result.get("mutable_attributes", []),
            transformation_applied=result.get("transformation_applied", {}),
            prompts=prompts
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error en generación: {str(e)}"
        )


@app.get("/")
async def root():
    return {
        "service": "DescripRender V8.1",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "generate": "POST /generate (multipart/form-data)"
        }
    }


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
