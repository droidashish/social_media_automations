from app.intelligence.clustering import cluster_items


def test_clustering_groups_related_titles_in_same_category():
    groups = cluster_items([
        {"id": "1", "title": "OpenAI releases new reasoning model", "category": "AI"},
        {"id": "2", "title": "OpenAI releases a new reasoning model", "category": "AI"},
        {"id": "3", "title": "NASA launches lunar mission", "category": "science"},
    ])
    assert len(groups) == 1
    assert set(groups[0].item_ids) == {"1", "2"}


def test_clustering_does_not_join_singletons_or_cross_categories():
    groups = cluster_items([
        {"id": "1", "title": "OpenAI releases reasoning model", "category": "AI"},
        {"id": "2", "title": "OpenAI releases reasoning model", "category": "business"},
    ])
    assert groups == []
