"""SENSOR-B5-I18 - T1 generation writer, manifests and atomic publication.

Reach for this package when a set of assembled T1 rows must become a published,
immutable, reproducible generation:

    staged = stage_generation(descriptor=generation, records=rows)
    receipt = T1GenerationWriter(root).publish(staged, input_manifests=manifests)

The three guarantees a consumer may rely on, and the reasons they hold:

* **Visibility is one link.**  Rows live in the accepted content-addressed blob
  store; the generation record is published with ``publish_no_replace``.  Until
  that file exists, no reader can see the generation at all.
* **Reproduction is byte-exact.**  Build time is in the receipt, never in the
  record, so identical inputs produce identical bytes and an identical
  ``content_digest``.
* **Corrections are additive.**  ``corrections_of`` names a DIFFERENT published
  generation; re-publishing an id with different content is refused.

``verify`` recomputes every partition digest and the record's own digest from
stored bytes, so "published" is measured, not asserted.

Not implemented here, deliberately: operator custody-source authority, provider
approval and the deferred replay-evidence binding.  A generation publishes the
``source_revision_mode`` it was built under; it cannot establish any of them.
"""

from __future__ import annotations

from .models import (
    GENERATION_RECORD_SCHEMA_VERSION,
    GenerationIntegrity,
    GenerationIntegrityReport,
    GenerationRefusal,
    PublicationReceipt,
    T1GenerationRecord,
    T1PartitionManifest,
)
from .writer import (
    GENERATION_DIRECTORY,
    PARTITION_ENCODING_VERSION,
    GenerationIntegrityError,
    GenerationPublicationError,
    PartitionPayload,
    PublishedGenerationReader,
    StagedGeneration,
    T1GenerationWriter,
    canonical_partition_bytes,
    content_digest_of,
    generation_fingerprint_of,
    generation_record_bytes,
    partition_boundary_of,
    stage_generation,
)

__all__ = [
    "GENERATION_DIRECTORY",
    "GENERATION_RECORD_SCHEMA_VERSION",
    "PARTITION_ENCODING_VERSION",
    "GenerationIntegrity",
    "GenerationIntegrityError",
    "GenerationIntegrityReport",
    "GenerationPublicationError",
    "GenerationRefusal",
    "PartitionPayload",
    "PublicationReceipt",
    "PublishedGenerationReader",
    "StagedGeneration",
    "T1GenerationRecord",
    "T1GenerationWriter",
    "T1PartitionManifest",
    "canonical_partition_bytes",
    "content_digest_of",
    "generation_fingerprint_of",
    "generation_record_bytes",
    "partition_boundary_of",
    "stage_generation",
]
