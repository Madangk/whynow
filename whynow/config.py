"""Load and check whynow.toml."""
import re
import tomllib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

TEMPLATE = Path(__file__).parent / "templates" / "whynow.toml"


class ConfigError(Exception):
    pass


def word_pattern(keyword: str) -> re.Pattern:
    """Match a keyword as a whole word or phrase, ignoring case ("spark" does not match "sparkle")."""
    return re.compile(r"(?<![a-z0-9])" + re.escape(keyword.lower()) + r"(?![a-z0-9])")


@dataclass
class SignalType:
    type: str
    label: str
    weight: float
    half_life_days: float
    max_age_days: int
    keywords: List[str] = field(default_factory=list)
    patterns: List[re.Pattern] = field(default_factory=list, repr=False)
    feed_keywords: List[str] = field(default_factory=list)
    feed_patterns: List[re.Pattern] = field(default_factory=list, repr=False)
    repo_keywords: List[str] = field(default_factory=list)
    repo_patterns: List[re.Pattern] = field(default_factory=list, repr=False)


@dataclass
class Config:
    seller_name: str
    seller_product: str
    fit_weight: float
    timing_weight: float
    as_of: Optional[date]
    fit_min: float
    timing_min: float
    industry_points: Dict[str, float]
    industry_max: float
    size_bands: List[Tuple[int, float]]
    size_max: float
    tech_fit: List[str]
    tech_points_per_match: float
    tech_max: float
    region_points: Dict[str, float]
    region_max: float
    signals: Dict[str, SignalType]
    path: Optional[Path] = None

    @property
    def job_signals(self) -> List[SignalType]:
        """Signal types matched against job titles, in config order."""
        return [s for s in self.signals.values() if s.keywords]

    @property
    def feed_signals(self) -> List[SignalType]:
        """Signal types matched against blog and changelog post titles, in config order."""
        return [s for s in self.signals.values() if s.feed_keywords]

    @property
    def repo_signals(self) -> List[SignalType]:
        """Signal types matched against new public GitHub repositories, in config order."""
        return [s for s in self.signals.values() if s.repo_keywords]

    def today(self) -> date:
        return self.as_of or date.today()


def _get(d: dict, *keys, default=None, required=True):
    cur = d
    for k in keys:
        if not isinstance(cur, dict) or k not in cur:
            if required:
                raise ConfigError(f"missing setting: {'.'.join(keys)}")
            return default
        cur = cur[k]
    return cur


def _num(value, name) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{name} must be a number, got {value!r}")
    return float(value)


def parse(data: dict, path: Optional[Path] = None) -> Config:
    as_of_raw = _get(data, "scoring", "as_of", required=False, default="") or ""
    try:
        as_of = date.fromisoformat(str(as_of_raw)) if str(as_of_raw).strip() else None
    except ValueError:
        raise ConfigError(f"scoring.as_of must be blank or a date like 2026-12-22, got {as_of_raw!r}")

    signals: Dict[str, SignalType] = {}
    for i, s in enumerate(_get(data, "signals")):
        name = f"signals[{i}]"
        t = str(_get(s, "type")).strip()
        if not t:
            raise ConfigError(f"{name}.type is empty")
        if t in signals:
            raise ConfigError(f"signal type '{t}' is listed twice")
        kws = [str(k).strip().lower() for k in s.get("keywords", []) if str(k).strip()]
        fkws = [str(k).strip().lower() for k in s.get("feed_keywords", []) if str(k).strip()]
        rkws = [str(k).strip().lower() for k in s.get("repo_keywords", []) if str(k).strip()]
        st = SignalType(t, str(s.get("label", t)), _num(_get(s, "weight"), f"{name}.weight"),
                        _num(_get(s, "half_life_days"), f"{name}.half_life_days"),
                        int(_num(_get(s, "max_age_days"), f"{name}.max_age_days")), kws, [word_pattern(k) for k in kws],
                        fkws, [word_pattern(k) for k in fkws], rkws, [word_pattern(k) for k in rkws])
        if st.half_life_days <= 0:
            raise ConfigError(f"{name}.half_life_days must be above 0")
        signals[t] = st

    bands = sorted((int(_num(b["min_employees"], "fit.size.bands.min_employees")), _num(b["points"], "fit.size.bands.points"))
                   for b in _get(data, "fit", "size", "bands"))
    cfg = Config(
        seller_name=str(_get(data, "seller", "name", required=False, default="")),
        seller_product=str(_get(data, "seller", "product", required=False, default="")),
        fit_weight=_num(_get(data, "scoring", "fit_weight"), "scoring.fit_weight"),
        timing_weight=_num(_get(data, "scoring", "timing_weight"), "scoring.timing_weight"),
        as_of=as_of,
        fit_min=_num(_get(data, "buckets", "fit_min"), "buckets.fit_min"),
        timing_min=_num(_get(data, "buckets", "timing_min"), "buckets.timing_min"),
        industry_points={k.strip().lower(): _num(v, f"fit.industry.points.{k}") for k, v in _get(data, "fit", "industry", "points").items()},
        industry_max=_num(_get(data, "fit", "industry", "max_points"), "fit.industry.max_points"),
        size_bands=bands,
        size_max=_num(_get(data, "fit", "size", "max_points"), "fit.size.max_points"),
        tech_fit=[str(t).strip().lower() for t in _get(data, "fit", "tech", "fit")],
        tech_points_per_match=_num(_get(data, "fit", "tech", "points_per_match"), "fit.tech.points_per_match"),
        tech_max=_num(_get(data, "fit", "tech", "max_points"), "fit.tech.max_points"),
        region_points={k.strip().lower(): _num(v, f"fit.region.points.{k}") for k, v in _get(data, "fit", "region", "points").items()},
        region_max=_num(_get(data, "fit", "region", "max_points"), "fit.region.max_points"),
        signals=signals,
        path=path,
    )
    total = cfg.industry_max + cfg.size_max + cfg.tech_max + cfg.region_max
    if abs(total - 100) > 0.01:
        raise ConfigError(f"the four fit max_points should add up to 100 (they add up to {total:g})")
    if abs(cfg.fit_weight + cfg.timing_weight - 1) > 0.01:
        raise ConfigError("scoring.fit_weight and scoring.timing_weight should add up to 1")
    return cfg


def load(path) -> Config:
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"no config file at {path}. Run 'whynow init' to create one.")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"{path.name} is not valid TOML: {e}") from e
    return parse(data, path)
