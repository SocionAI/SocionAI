# AI Content Generation Engine & Brand Guardrails

**Document ID:** `AI-GEN-001`  
**Classification:** Content Creation Workflows & Brand Compliance Rules  
**Capabilities:** Multi-Channel Copy, Image Generation Briefs, Content Moderation  

---

## 1. Network-Specific Content Constraint Rules

A single campaign concept must be transformed into distinct network-compliant formats:

| Target Platform | Character Limit | Ideal Length | Hashtag Strategy | Formatting Constraints |
| :--- | :--- | :--- | :--- | :--- |
| **Google Business Profile** | 1,500 chars | 150 - 300 chars | Zero hashtags (not used in GBP search). | Strong CTA required (e.g., "Call Now", "Learn More"). |
| **Instagram** | 2,200 chars | 150 - 400 chars | 10 - 20 targeted hashtags. | Visual hook in first 125 chars (before "more" fold). |
| **Facebook** | 63,206 chars | 80 - 150 chars | 1 - 3 optional hashtags. | Conversational, community-focused, question CTA. |
| **LinkedIn** | 3,000 chars | 800 - 1,500 chars | 3 - 5 professional topic tags. | Thought leadership formatting with clean line breaks. |
| **X (Twitter)** | 280 chars | 200 - 260 chars | 1 - 2 trending/niche hashtags. | Punchy, single takeaway with link or media tag. |

---

## 2. Multi-Variant Generation Pipeline

When a marketer triggers AI generation, the engine produces **3 distinct variants**:

1. **Variant A — Direct Promotional:** Clear product/offer focus with an urgent call-to-action.
2. **Variant B — Storytelling / Educational:** Behind-the-scenes, tips, or value-driven narrative.
3. **Variant C — Engagement / Question:** Poll or open-ended question designed to drive user comments.

---

## 3. Safety Guardrails & Forbidden Word Filtering

```mermaid
flowchart TD
    TEXT["Generated Raw Text"] --> SCAN1{"Regex PII Filter<br/>(Credit cards, emails, SSNs)"}
    SCAN1 -- Violation --> REDACT["Redact Sensitive Data"]
    SCAN1 -- Clean --> SCAN2{"Brand Negative Lexicon Check<br/>(Tenant forbidden words)"}
    SCAN2 -- Match Found --> REWRITE["Trigger Auto-Correction Prompt"]
    SCAN2 -- Clean --> SCAN3{"Toxicity & Sentiment Guardrail"}
    SCAN3 -- Passed --> VALID["Content Validated for Delivery"]
```
