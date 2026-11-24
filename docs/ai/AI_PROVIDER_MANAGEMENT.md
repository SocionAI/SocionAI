# AI Provider Management & Failover Router

**Document ID:** `AI-PROV-001`  
**Classification:** Multi-Provider AI Resilience & Integration Specification  
**Supported Providers:** Google Gemini, OpenAI, Anthropic, Stability AI, Replicate  

---

## 1. Unified AI Provider Interface (`AiProviderPort`)

All AI model interactions pass through an abstracted Python port:

```python
class AiProviderPort(ABC):
    @abstractmethod
    async def generate_text(self, prompt: str, system_prompt: str, config: ModelConfig) -> GenerationResult:
        pass

    @abstractmethod
    async def generate_image(self, prompt: str, aspect_ratio: str, config: ImageConfig) -> ImageResult:
        pass

    @abstractmethod
    async def generate_embeddings(self, text: str) -> List[float]:
        pass
```

---

## 2. Multi-Provider Hierarchy & Failover Strategy

```mermaid
flowchart TD
    REQ["Inbound Generation Request"] --> TIER1{"Primary Provider:<br/>Google Gemini 1.5 Pro"}
    TIER1 -- Success --> COMPLETED["Return Result"]
    TIER1 -- "Timeout (> 8s) or 5xx / 429" --> TIER2{"Secondary Provider:<br/>OpenAI GPT-4o"}
    TIER2 -- Success --> COMPLETED
    TIER2 -- "Failure" --> TIER3{"Tertiary Fallback:<br/>Anthropic Claude 3.5 Sonnet"}
    TIER3 -- Success --> COMPLETED
    TIER3 -- "All Failed" --> ERR["Return AI_PROVIDER_DOWN Error<br/>(Retry with backoff)"]
```

---

## 3. Model Assignment Matrix by Task

| Operational Task | Primary Model | Fallback Model | Justification |
| :--- | :--- | :--- | :--- |
| **Long-form Post Drafting** | Gemini 1.5 Pro | GPT-4o | Superior 1M+ context window; rich reasoning on brand documents. |
| **Fast Review Replies** | Gemini 1.5 Flash | GPT-4o-mini | Sub-second response latency; low cost per execution. |
| **Social Media Image Creation** | Stability AI SDXL | FLUX.1 (Replicate) | Photorealistic commercial marketing imagery; precise aspect ratios. |
| **Embeddings & Search** | OpenAI `text-embedding-3-small` | Google `text-embedding-004` | Cost-effective, high MTEB benchmark retrieval score. |
