"""Unit tests for pipeline components."""

from packages.core.pipeline.chunker import chunk_content, Chunk, PIPELINE_VERSION
from packages.core.pipeline.aligner import jaccard_similarity
from packages.core.pipeline.patch_planner import PatchPlan
from packages.core.domain.models import PatchItemAction
from uuid import uuid4


def test_chunk_single():
    chunks = chunk_content("Hello world")
    assert len(chunks) == 1
    assert chunks[0].text == "Hello world"
    assert chunks[0].index == 0


def test_chunk_deterministic():
    content = "A" * 2000
    c1 = chunk_content(content, window_size=500, overlap=100)
    c2 = chunk_content(content, window_size=500, overlap=100)
    assert len(c1) == len(c2)
    for a, b in zip(c1, c2):
        assert a.content_hash == b.content_hash
        assert a.text == b.text


def test_chunk_different_params():
    content = "A" * 2000
    c1 = chunk_content(content, window_size=500, overlap=100)
    c2 = chunk_content(content, window_size=500, overlap=50)
    # Different overlap → different chunk count
    assert len(c1) != len(c2) or c1[-1].content_hash != c2[-1].content_hash


def test_chunk_empty():
    assert chunk_content("") == []


def test_jaccard_identical():
    assert jaccard_similarity("hello", "hello") == 1.0


def test_jaccard_similar():
    score = jaccard_similarity("刘慈欣", "刘慈欣（科幻作家）")
    assert 0.1 < score < 1.0  # Some overlap but not identical


def test_jaccard_different():
    score = jaccard_similarity("abc", "xyz")
    assert score < 0.3


def test_jaccard_empty():
    assert jaccard_similarity("", "hello") == 0.0


def test_patch_plan():
    gs_id = uuid4()
    plan = PatchPlan(graph_space_id=gs_id)
    assert plan.is_empty

    plan.add_create_entity(name="Test", content="A test entity")
    assert not plan.is_empty
    assert len(plan.items) == 1
    assert plan.items[0].action == PatchItemAction.CREATE_ENTITY


def test_patch_plan_update():
    gs_id = uuid4()
    family_id = uuid4()
    plan = PatchPlan(graph_space_id=gs_id)

    plan.add_update_entity(family_id=family_id, new_content="Updated")
    assert plan.items[0].action == PatchItemAction.UPDATE_ENTITY
    assert plan.items[0].target_family_id == family_id


def test_patch_plan_to_patch():
    gs_id = uuid4()
    job_id = uuid4()
    plan = PatchPlan(graph_space_id=gs_id)
    plan.add_create_entity(name="E1", content="Entity 1")
    plan.add_create_entity(name="E2", content="Entity 2")

    patch = plan.to_patch(job_id=job_id)
    assert patch.graph_space_id == gs_id
    assert patch.job_id == job_id
    assert len(patch.items) == 2
    assert patch.status == "pending"
    # All items should have the patch_id set
    for item in patch.items:
        assert item.patch_id == patch.id


def test_patch_plan_summary():
    gs_id = uuid4()
    plan = PatchPlan(graph_space_id=gs_id)
    plan.add_create_entity(name="E1", content="C1")
    plan.add_create_relation(entity1_family_id=uuid4(), entity2_family_id=uuid4(), content="R1")

    summary = plan.summary()
    assert summary["total_items"] == 2
    assert "create_entity" in summary["actions"]
    assert "create_relation" in summary["actions"]
