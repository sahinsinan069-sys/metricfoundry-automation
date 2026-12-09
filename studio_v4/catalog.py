"""Editorial candidates and reproducible fictional casting briefs, not generated likenesses."""
import hashlib

CHANNELS = {
    "MetricFoundry": {"active": True, "niches": ["engineering", "technology", "science", "ai", "architecture", "everyday-mechanisms"]},
    "MysteryFoundry": {"active": False, "niches": ["mystery", "history", "mythology", "alternate-history", "discoveries", "thriller"]},
    "HumanFoundry": {"active": False, "niches": ["psychology", "behavior", "relationships", "emotion", "comedy", "dialogue", "fictional-social-experiments", "philosophy", "motivation"]},
    "FutureFoundry": {"active": False, "niches": ["space", "science-fiction", "future", "robots", "alternative-realities", "humanity-future"]},
    "StoryFoundry": {"active": False, "niches": ["mini-documentaries", "mini-series", "interactive-stories", "educational-stories", "success-failure", "survival", "finance-education", "business", "luxury", "careers", "culture", "general-knowledge", "comparisons"]},
    "NatureFoundry": {"active": False, "niches": ["animals", "nature", "natural-events"]},
}
STYLES = ("technical presenter", "documentary narrator", "cinematic fictional adult", "historical fictional adult", "stylized robot", "3D cartoon adult")
PERSONALITIES = ("curious and precise", "calm and analytical", "energetic and witty", "empathetic and thoughtful", "measured and dramatic")
PALETTES = ("navy copper", "teal cream", "charcoal amber", "olive silver", "burgundy sand")
def cast_catalog():
    result = []
    for i in range(30):
        style = STYLES[i % len(STYLES)]
        identity = f"MF-C{i+1:03}"
        seed = int(hashlib.sha256(identity.encode()).hexdigest()[:8], 16)
        result.append(dict(id=identity, seed=seed, fictional=True, adult_age=25+(i*7)%43,
            presentation=("woman","man","androgynous")[i%3], style=style,
            face_brief=f"original {'oval' if i%2 else 'angular'} face; distinct nose/eye geometry variant {i+1}; no celebrity reference",
            wardrobe=f"{PALETTES[i//6]} outfit, design {i+1}", personality=PERSONALITIES[i//6],
            voice_brief=f"original English voice; cadence {['measured','bright','warm'][i%3]}; voice slot {i+1}",
            voice_asset=None, reference_asset=None, status="brief_only",
            motion=["blink","head_turn","gesture","walk","dialogue"]))
    return result
