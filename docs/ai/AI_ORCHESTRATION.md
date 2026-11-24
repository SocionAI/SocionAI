# AI Orchestration Engine Architecture

**Document ID:** `AI-ORCH-001`  
**Classification:** Enterprise AI Engineering Architecture  
**Scope:** Multi-Model Orchestration, RAG Knowledge Retrieval, Guardrails  

---

## 1. AI Orchestration Engine Overview

The AI Orchestration Engine (`apps/backend/app/modules/ai_engine/`) serves as the intelligent brain of the platform. It abstracts raw LLMs behind a governed enterprise pipeline that guarantees brand compliance, factual correctness, platform-specific formatting, and safety moderation.

```mermaid
flowchart TD
    REQ["Content Generation Request<br/>(Topic, Target Channels, Location ID)"] --> CTX["Context Assembler<br/>Retrieve BusinessContext & Brand Voice"]
    CTX --> RAG["Vector Retrieval (pgvector)<br/>Retrieve Historical High-Performing Posts"]
    RAG --> PROMPT["Prompt Manager<br/>Compile System & User Prompts"]
    PROMPT --> MOD_PRE["Pre-Generation Guardrail<br/>PII Masking & Toxicity Check"]
    MOD_PRE --> ROUTER["Multi-Provider Router<br/>(Gemini 1.5, GPT-4o, Claude 3.5)"]
    ROUTER --> LLM["Target LLM Execution"]
    LLM --> MOD_POST["Post-Generation Guardrail<br/>Fact Check, Character Count, Hashtags"]
    MOD_POST --> FORMAT["Channel Formatter<br/>Generate GBP, Meta, LinkedIn, X Variants"]
    FORMAT --> OUT["Return Approved Content DTO"]
```

---

## 2. Brand Context Retrieval & pgvector RAG Pipeline

To ensure AI copy sounds like the specific business rather than a generic bot, the system maintains a vector knowledge base in PostgreSQL using the `pgvector` extension:

1. **Brand Voice Ingestion:** Businesses define their tone ("Friendly, conversational, foodie jargon"), target audience, and forbidden terms ("cheap", "discount").
2. **High-Performing Historical Posts:** Posts with high engagement (> 5% engagement rate) are embedded into `ai_embeddings` using `text-embedding-3-small` (1536 dimensions) or `text-multilingual-embedding-002` (768 dimensions).
3. **Similarity Retrieval:** During prompt assembly, cosine distance (`<=>`) queries retrieve the top 3 most relevant historical posts as few-shot examples:
   ```sql
   SELECT content_text, engagement_score 
   FROM publishing_posts 
   ORDER BY embedding <=> :query_vector 
   LIMIT 3;
   ```

---

## 3. Human-in-the-Loop Review Guardrails

The platform enforces strict human approval rules:
- **Autonomous Drafting:** AI may freely draft posts, captions, review replies, and image briefs.
- **Publishing Gate:** AI can **never** publish directly to live social networks without passing through an explicit human approval or meeting a pre-configured automated low-risk approval policy (e.g. 5-star review thank-you replies).
