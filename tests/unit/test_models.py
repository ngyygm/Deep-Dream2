"""Unit tests for domain models."""

from uuid import uuid4

from packages.core.domain.models import (
    Job, JobStep, JobStatus, JobStepStatus,
    GraphSpace, Episode, EntityFamily, EntityVersion,
    Patch, PatchItem, PatchItemAction,
)


def test_graph_space_creation():
    gs = GraphSpace(name="test")
    assert gs.name == "test"
    assert gs.id is not None


def test_episode_creation():
    ep = Episode(
        graph_space_id=uuid4(),
        content="Test content",
        source="test",
    )
    assert ep.content == "Test content"
    assert ep.episode_type == "narrative"


def test_job_progress():
    job = Job(
        graph_space_id=uuid4(),
        job_type="ingest",
        steps=[
            JobStep(job_id=uuid4(), name="chunk", weight=1.0, progress=1.0),
            JobStep(job_id=uuid4(), name="extract", weight=2.0, progress=0.5),
            JobStep(job_id=uuid4(), name="align", weight=1.0, progress=0.0),
        ],
    )
    # (1.0*1.0 + 2.0*0.5 + 1.0*0.0) / (1.0+2.0+1.0) = 2.0/4.0 = 0.5
    assert abs(job.overall_progress() - 0.5) < 0.001


def test_job_no_steps():
    job = Job(graph_space_id=uuid4(), job_type="ingest")
    assert job.overall_progress() == 0.0


def test_entity_family_version():
    family = EntityFamily(graph_space_id=uuid4(), name="Test Entity")
    version = EntityVersion(family_id=family.id, content="Description", version_no=1)
    assert version.family_id == family.id
    assert version.version_no == 1


def test_patch_with_items():
    patch = Patch(
        graph_space_id=uuid4(),
        items=[
            PatchItem(action=PatchItemAction.CREATE_ENTITY, payload={"name": "E1"}),
            PatchItem(action=PatchItemAction.CREATE_RELATION, payload={"content": "R1"}),
        ],
    )
    assert len(patch.items) == 2
    assert patch.status == "pending"
