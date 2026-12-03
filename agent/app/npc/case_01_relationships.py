"""CASE 01 relationship seed for the current IDs, retained for versioned replay."""

from types import MappingProxyType

from .relationships import RelationshipScores

CASE_01_RELATIONSHIPS_V1 = MappingProxyType(
    {
        ("dohyeon", "jaehyeon"): RelationshipScores(80, 10, 90),
        ("jaehyeon", "dohyeon"): RelationshipScores(75, 10, 80),
        ("dohyeon", "seoyun"): RelationshipScores(65, 25, 25),
        ("seoyun", "dohyeon"): RelationshipScores(55, 30, 45),
        ("seoyun", "harin"): RelationshipScores(75, 15, 40),
        ("harin", "seoyun"): RelationshipScores(75, 25, 45),
        ("seoyun", "jaehyeon"): RelationshipScores(70, 10, 30),
        ("jaehyeon", "seoyun"): RelationshipScores(70, 15, 80),
        ("harin", "jaehyeon"): RelationshipScores(84, 20, 70),
        ("jaehyeon", "harin"): RelationshipScores(61, 10, 23),
        ("dohyeon", "harin"): RelationshipScores(45, 30, 20),
        ("harin", "dohyeon"): RelationshipScores(55, 20, 20),
        ("dohyeon", "investigator"): RelationshipScores(50, 0, 0),
        ("jaehyeon", "investigator"): RelationshipScores(50, 0, 0),
        ("seoyun", "investigator"): RelationshipScores(50, 0, 0),
        ("harin", "investigator"): RelationshipScores(50, 0, 0),
    }
)
