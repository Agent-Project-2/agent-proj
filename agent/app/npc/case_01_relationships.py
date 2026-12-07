"""CASE 01 relationship seed for the current IDs, retained for versioned replay."""

from types import MappingProxyType

from .relationships import RelationshipScores

CASE_01_RELATIONSHIPS_V1 = MappingProxyType(
    {
        ("taeseok", "seonwoo"): RelationshipScores(80, 10, 90),
        ("seonwoo", "taeseok"): RelationshipScores(75, 10, 80),
        ("taeseok", "yeojin"): RelationshipScores(65, 25, 25),
        ("yeojin", "taeseok"): RelationshipScores(55, 30, 45),
        ("yeojin", "haewon"): RelationshipScores(75, 15, 40),
        ("haewon", "yeojin"): RelationshipScores(75, 25, 45),
        ("yeojin", "seonwoo"): RelationshipScores(70, 10, 30),
        ("seonwoo", "yeojin"): RelationshipScores(70, 15, 80),
        ("haewon", "seonwoo"): RelationshipScores(84, 20, 70),
        ("seonwoo", "haewon"): RelationshipScores(61, 10, 23),
        ("taeseok", "haewon"): RelationshipScores(45, 30, 20),
        ("haewon", "taeseok"): RelationshipScores(55, 20, 20),
        ("taeseok", "investigator"): RelationshipScores(50, 0, 0),
        ("seonwoo", "investigator"): RelationshipScores(50, 0, 0),
        ("yeojin", "investigator"): RelationshipScores(50, 0, 0),
        ("haewon", "investigator"): RelationshipScores(50, 0, 0),
    }
)
