from app.intelligence.ranker import engagement_score, quality_score, source_credibility
from app.intelligence.schemas import RankedSignals


def test_quality_score_uses_configured_dimension_weights():
    signals = RankedSignals(relevance=1, insight_density=1, novelty=1,
                            source_credibility=1, engagement=0)
    assert quality_score(signals) == 0.9


def test_quality_score_renormalizes_when_engagement_is_missing():
    signals = RankedSignals(relevance=0.8, insight_density=0.6, novelty=0.4,
                            source_credibility=1, engagement=None)
    assert quality_score(signals) == 0.6889


def test_engagement_is_log_scaled_and_optional():
    assert engagement_score({"score": 0, "comments": 0}) == 0
    assert engagement_score({"score": 100000}) == 1
    assert engagement_score({"other": "not a count"}) is None


def test_source_credibility_can_be_configured_by_exact_source_or_type():
    configured = {"rss:Example": 0.9, "github": 0.7, "default": 0.5}
    assert source_credibility("rss:Example", configured) == 0.9
    assert source_credibility("github", configured) == 0.7
    assert source_credibility("x", configured) == 0.5
