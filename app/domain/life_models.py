"""Typed family, marriage, parentage, and succession records.

Records preserve lineage history independently of current character status.
IDs, timestamps, and causative events are supplied by the caller.
"""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

class LifeModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

class MarriageRecord(LifeModel):
    marriage_id: str = Field(min_length=1)
    partner_ids: list[str] = Field(min_length=2, max_length=2)
    status: Literal["혼인", "해소", "사별"] = "혼인"
    married_at_shijin: StrictInt = Field(ge=0)
    ended_at_shijin: StrictInt | None = Field(default=None, ge=0)
    ended_event_id: str | None = Field(default=None, min_length=1)
    event_id: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_marriage(self):
        if self.partner_ids[0] == self.partner_ids[1]:
            raise ValueError("marriage partners must be distinct")
        active = self.status == "혼인"
        if active != (self.ended_at_shijin is None) or active != (self.ended_event_id is None):
            raise ValueError("marriage status, end timestamp, and end event are inconsistent")
        if self.ended_at_shijin is not None and self.ended_at_shijin < self.married_at_shijin:
            raise ValueError("marriage cannot end before it begins")
        return self

class ParentChildRecord(LifeModel):
    relation_id: str = Field(min_length=1)
    parent_ids: list[str] = Field(min_length=1, max_length=2)
    child_id: str = Field(min_length=1)
    born_at_shijin: StrictInt = Field(ge=0)
    event_id: str = Field(min_length=1)

    @field_validator("parent_ids")
    @classmethod
    def validate_unique_parents(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("parent IDs must be unique")
        return value

    @model_validator(mode="after")
    def validate_parentage(self):
        if self.child_id in self.parent_ids:
            raise ValueError("a character cannot be their own parent")
        return self

class SuccessionRecord(LifeModel):
    succession_id: str = Field(min_length=1)
    predecessor_id: str = Field(min_length=1)
    successor_id: str = Field(min_length=1)
    occurred_at_shijin: StrictInt = Field(ge=0)
    event_id: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_successor(self):
        if self.predecessor_id == self.successor_id:
            raise ValueError("predecessor and successor must differ")
        return self

class DeathRecord(LifeModel):
    death_id: str = Field(min_length=1)
    character_id: str = Field(min_length=1)
    cause: str = Field(min_length=1)
    occurred_at_shijin: StrictInt = Field(ge=0)
    event_id: str = Field(min_length=1)
    inherited_by: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def validate_death(self):
        if self.inherited_by == self.character_id:
            raise ValueError("a deceased character cannot inherit their own estate")
        return self


class FamilyRecord(LifeModel):
    family_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    member_ids: list[str] = Field(min_length=1)
    founder_id: str = Field(min_length=1)
    head_id: str | None = Field(default=None, min_length=1)
    established_at_shijin: StrictInt = Field(ge=0)
    marriages: list[MarriageRecord] = Field(default_factory=list)
    parent_child: list[ParentChildRecord] = Field(default_factory=list)
    succession_history: list[SuccessionRecord] = Field(default_factory=list)

    @field_validator("member_ids")
    @classmethod
    def validate_members(cls, value):
        if any(not member.strip() for member in value):
            raise ValueError("family member IDs cannot be blank")
        if len(value) != len(set(value)):
            raise ValueError("family member IDs must be unique")
        return value

    @model_validator(mode="after")
    def validate_roster(self):
        members = set(self.member_ids)
        if self.founder_id not in members:
            raise ValueError("family founder must be a family member")
        if self.head_id is not None and self.head_id not in members:
            raise ValueError("family head must be a family member")
        return self

__all__ = ["DeathRecord", "FamilyRecord", "MarriageRecord", "ParentChildRecord", "SuccessionRecord"]
