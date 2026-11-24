"""Legacy receipt checkpoints (decision A4).

One row per signed migration manifest. The manifest lists every pre-envelope receipt
with its evidence label and legacy flag. The row records what was signed, by whom, and
the counts. It does not copy receipt content.
"""

from sqlalchemy import Float, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from harmos.database import Base


class LegacyReceiptCheckpointModel(Base):
    __tablename__ = "legacy_receipt_checkpoints"
    __table_args__ = (
        UniqueConstraint("checkpoint_id", name="uq_legacy_checkpoint_id"),
        UniqueConstraint("manifest_sha256", name="uq_legacy_checkpoint_manifest"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    checkpoint_id: Mapped[str] = mapped_column(String(40), nullable=False)
    manifest_sha256: Mapped[str] = mapped_column(String(128), nullable=False)
    manifest_path: Mapped[str] = mapped_column(String(256), nullable=False)
    signer_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    pqc_verified: Mapped[int] = mapped_column(Integer, nullable=False)
    legacy_unverified: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[float] = mapped_column(Float, nullable=False)
