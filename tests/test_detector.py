"""Unit tests for the detector.

Fake keys are assembled at runtime (prefix + filler) so this file contains no
key-shaped literals that a secret scanner would flag.
"""

from app.detector import MASK, get_supported_providers, scan, scan_file

SK = "sk-"
SK_ANT = "sk-ant-api03-"
OPENROUTER = "sk-or-v1-"
GROQ = "gsk_"
XAI = "xai-"
FIREWORKS = "fw_"
TVLY = "tvly-"
GOOGLE = "AIza"
COHERE_CONTEXT = "CO_API_KEY = "
HF = "hf_"
MISTRAL = "md-"
TOGETHER = "together_"
PERPLEXITY = "pplx-"
REPLICATE = "r8_"
BODY = "A1b2C3d4E5f6G7h8I9j0KlMn"  # 24 chars, clearly fake
REPLICATE_BODY = (BODY * 2)[:37]
GOOGLE_BODY = "A1b2C3d4E5f6G7h8I9j0KlMnOpQrStUvWxY"  # 35 chars, fake
HF_BODY = GOOGLE_BODY[:-1]
ANTHROPIC_BODY = (GOOGLE_BODY * 3)[:93] + "AA"
COHERE_BODY = (GOOGLE_BODY * 2)[:40]


def test_masks_sk_key():
    masked, findings = scan(f"key={SK}{BODY}")
    assert masked == f"key={SK}{MASK}"
    assert [f.type for f in findings] == ["openai"]


def test_masks_tvly_key():
    masked, findings = scan(f"{TVLY}{BODY}")
    assert masked == f"{TVLY}{MASK}"
    assert findings[0].type == "tavily"


def test_masks_project_and_dashed_variants_fully():
    text = f"{SK}proj-{BODY} {TVLY}{BODY}"
    masked, findings = scan(text)
    assert masked == f"{SK}proj-{MASK} {TVLY}{MASK}"
    assert len(findings) == 2
    assert [f.type for f in findings] == ["openai", "tavily"]


def test_multiple_keys_and_offsets_point_at_original_text():
    key1, key2 = f"{SK}{BODY}", f"{TVLY}{BODY}"
    text = f"a {key1} b\n{key2}"
    masked, findings = scan(text)
    assert masked == f"a {SK}{MASK} b\n{TVLY}{MASK}"
    assert text[findings[0].start:findings[0].end] == key1
    assert text[findings[1].start:findings[1].end] == key2


def test_raw_secret_not_present_in_findings():
    _, findings = scan(f"{SK}{BODY}")
    assert BODY not in repr(findings)


def test_ignores_short_tokens_and_words():
    text = "sk-learn is fine, so is tvly-x and sk-"
    masked, findings = scan(text)
    assert masked == text
    assert findings == []


def test_ignores_prefix_inside_other_words():
    text = f"risk-{BODY} and task-{BODY}"
    masked, findings = scan(text)
    assert masked == text
    assert findings == []


def test_key_in_quotes_and_json():
    text = f'{{"api_key": "{SK}{BODY}"}}'
    masked, _ = scan(text)
    assert masked == f'{{"api_key": "{SK}{MASK}"}}'


def test_empty_input():
    assert scan("") == ("", [])


def test_masks_anthropic_key():
    masked, findings = scan(f"{SK_ANT}{ANTHROPIC_BODY}")
    assert masked == f"{SK_ANT}{MASK}"
    assert findings[0].type == "anthropic"


def test_anthropic_key_must_match_documented_format():
    text = f"{SK_ANT}{BODY}"
    assert scan(text) == (text, [])


def test_masks_openrouter_key_before_generic_sk_prefix():
    masked, findings = scan(f"{OPENROUTER}{BODY}")
    assert masked == f"{OPENROUTER}{MASK}"
    assert findings[0].type == "openrouter"


def test_masks_groq_key():
    masked, findings = scan(f"{GROQ}{BODY}")
    assert masked == f"{GROQ}{MASK}"
    assert findings[0].type == "groq"


def test_masks_xai_key():
    masked, findings = scan(f"{XAI}{BODY}")
    assert masked == f"{XAI}{MASK}"
    assert findings[0].type == "xai"


def test_masks_fireworks_key():
    masked, findings = scan(f"{FIREWORKS}{BODY}")
    assert masked == f"{FIREWORKS}{MASK}"
    assert findings[0].type == "fireworks"


def test_masks_google_key():
    masked, findings = scan(f"{GOOGLE}{GOOGLE_BODY}")
    assert masked == f"{GOOGLE}{MASK}"
    assert findings[0].type == "google"


def test_ignores_google_environment_variable_name():
    text = "GOOGLE_APPLICATION_CREDENTIALS"
    assert scan(text) == (text, [])


def test_ignores_prose_that_looks_like_openai_prefix():
    text = (
        "sk-learn-is-great-tool and sk-learn-is-a-longer-tool "
        "fw_this-is-a-fake-key hf_this-is-a-fake-key "
        "cohere-this-is-a-fake-key together_this-is-a-fake-key "
        "md-this-is-a-fake-key GOOGLE_APPLICATION_CREDENTIALS"
    )
    assert scan(text) == (text, [])


def test_ignores_low_entropy_token_shaped_text():
    text = f"{SK}{'a' * 24}"
    assert scan(text) == (text, [])


def test_google_key_must_have_exact_provider_length():
    text = f"{GOOGLE}{GOOGLE_BODY[:-1]}"
    assert scan(text) == (text, [])


def test_file_ignore_marker_suppresses_only_its_line():
    first = f"API_KEY = {SK}{BODY}  # keyshield:ignore\n"
    second = f"OTHER_KEY = {SK}{BODY}\n"
    masked, findings = scan_file(first + second)
    assert masked == first + f"OTHER_KEY = {SK}{MASK}\n"
    assert len(findings) == 1
    assert findings[0].start == len(first) + len("OTHER_KEY = ")


def test_masks_cohere_key():
    masked, findings = scan(f"{COHERE_CONTEXT}{COHERE_BODY}")
    assert masked == f"{COHERE_CONTEXT}{MASK}"
    assert findings[0].type == "cohere"


def test_ignores_cohere_prefix_without_api_key_context():
    text = f"cohere-{BODY}"
    assert scan(text) == (text, [])


def test_cohere_key_must_have_exact_contextual_length():
    text = f"{COHERE_CONTEXT}{COHERE_BODY[:-1]}"
    assert scan(text) == (text, [])


def test_masks_huggingface_key():
    masked, findings = scan(f"{HF}{HF_BODY}")
    assert masked == f"{HF}{MASK}"
    assert findings[0].type == "huggingface"


def test_huggingface_key_must_have_exact_provider_length():
    text = f"{HF}{BODY}"
    assert scan(text) == (text, [])


def test_masks_mistral_key():
    masked, findings = scan(f"{MISTRAL}{BODY}")
    assert masked == f"{MISTRAL}{MASK}"
    assert findings[0].type == "mistral"


def test_masks_together_key():
    masked, findings = scan(f"{TOGETHER}{BODY}")
    assert masked == f"{TOGETHER}{MASK}"
    assert findings[0].type == "together"


def test_masks_perplexity_key():
    masked, findings = scan(f"{PERPLEXITY}{BODY}")
    assert masked == f"{PERPLEXITY}{MASK}"
    assert findings[0].type == "perplexity"


def test_masks_replicate_key():
    token = REPLICATE + REPLICATE_BODY
    text = f'Bearer "{token}"'
    masked, findings = scan(text)
    assert masked == f'Bearer "{REPLICATE}{MASK}"'
    assert [finding.type for finding in findings] == ["replicate"]
    assert text[findings[0].start:findings[0].end] == token


def test_replicate_requires_exact_length_and_token_boundaries():
    token = REPLICATE + REPLICATE_BODY
    for text in (token[:-1], token + "Z", "id_" + token, token + "-suffix", REPLICATE + "A" * 37):
        assert scan(text) == (text, [])


def test_multiple_providers_in_one_text():
    text = f"{SK}{BODY} {SK_ANT}{ANTHROPIC_BODY} {GOOGLE}{GOOGLE_BODY} {HF}{HF_BODY}"
    masked, findings = scan(text)
    assert len(findings) == 4
    assert [f.type for f in findings] == ["openai", "anthropic", "google", "huggingface"]


def test_get_supported_providers():
    providers = get_supported_providers()
    assert len(providers) > 2  # More than just sk- and tvly-
    provider_names = {p["provider"] for p in providers}
    assert "openai" in provider_names
    assert "anthropic" in provider_names
    assert "google" in provider_names
    assert "cohere" in provider_names
    assert {"openrouter", "groq", "xai", "fireworks"} <= provider_names
    assert all(not scan(provider["example"])[1] for provider in providers)
