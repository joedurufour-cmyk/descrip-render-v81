import os
import json
import base64
from typing import Optional
from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError
from dotenv import load_dotenv
from PIL import Image
import io

# Nuevo SDK Google GenAI
from google import genai
from google.genai import types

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
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp")

gemini_client = None
if GEMINI_API_KEY:
    try:
        gemini_client = genai.Client(api_key=GEMINI_API_KEY)
    except Exception as e:
        print(f"ERROR: No se pudo configurar Gemini client: {e}")
else:
    print("WARNING: GEMINI_API_KEY no configurada. El servicio no funcionará.")


@app.get("/health")
async def health_check():
    """Endpoint de salud para monitoreo."""
    return {
        "status": "ok",
        "version": "1.0.0",
        "model": GEMINI_MODEL,
        "gemini_configured": gemini_client is not None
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
    if not gemini_client:
        raise HTTPException(
            status_code=503,
            detail="Gemini API no configurada. Verifica GEMINI_API_KEY."
        )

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

    # Procesar con Gemini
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

        full_prompt = SYSTEM_PROMPT + "\n\n" + transformation_instruction

        # Cargar imagen con PIL
        pil_image = Image.open(io.BytesIO(image_bytes))

        # Llamar a Gemini 2.0 Flash
        response = gemini_client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[full_prompt, pil_image],
            config=types.GenerateContentConfig(
                temperature=0.7,
                top_p=0.95,
                top_k=40,
                max_output_tokens=8192,
                response_mime_type="application/json"
            )
        )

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
        import traceback
        traceback.print_exc()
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
