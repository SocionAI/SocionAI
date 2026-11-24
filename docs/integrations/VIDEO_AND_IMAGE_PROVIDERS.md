# AI Video and Image Generation Providers Architecture

**Document ID:** `INT-MEDIA-001`  
**Classification:** Generative Creative Asset Integration Specification  
**Supported Providers:** Stability AI, FLUX.1, Runway, Replicate, AWS S3 / MinIO  
**Lifecycle Status:** Phase 2 Studio Expansion  

---

## 1. Generative Media Studio Architecture

```mermaid
flowchart TD
    PROMPT["User Topic / Brand Brief"] --> LLM["LLM Creative Prompt Expander<br/>(Translates to photorealistic diffusion prompt)"]
    LLM --> ROUTE{"Asset Type"}
    
    ROUTE -- Static Image --> DIFFUSION["Stability AI SDXL / FLUX.1<br/>Direct generation API"]
    ROUTE -- Video Script / Reel --> VIDEO_AI["Runway Gen-3 / Replicate<br/>Video generation API"]
    
    DIFFUSION & VIDEO_AI --> STORAGE["Persist Asset to S3 / MinIO CDN<br/>(Generate permanent signed URL)"]
    STORAGE --> DB["Record in post_media<br/>(Dimensions, aspect ratio, rights metadata)"]
    DB --> COMPOSER["Attach to Omnichannel Post Composer"]
```

---

## 2. Aspect Ratio Transformation Matrix

The media pipeline validates and crops generated visual assets to meet exact network specifications:

| Aspect Ratio | Pixel Resolution | Target Platforms & Placements |
| :--- | :--- | :--- |
| **1:1 (Square)** | 1080 x 1080 px | Instagram Feed, Facebook Feed, LinkedIn Feed, X. |
| **4:5 (Portrait)** | 1080 x 1350 px | Instagram Feed (Optimal vertical engagement), Facebook Feed. |
| **9:16 (Vertical)** | 1080 x 1920 px | Instagram Reels, Facebook Reels, YouTube Shorts, WhatsApp Status. |
| **16:9 (Landscape)**| 1920 x 1080 px | LinkedIn Articles, YouTube Long-form, Google Business Profile Cover. |

---

## 3. Commercial Rights & Metadata Compliance

- Every generated asset stores provenance metadata in `post_media`:
  - `generator_provider`: E.g., `stability_ai`, `flux_replicate`.
  - `model_version`: E.g., `stable-diffusion-xl-1024-v1-0`.
  - `prompt_seed`: Deterministic seed number for exact visual reproduction.
  - `commercial_license_tier`: Standard commercial enterprise license.
