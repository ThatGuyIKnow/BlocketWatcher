"""
Pre-seeded database of PC components with estimated used-market prices (SEK).
Prices are mid-range used market values on the Swedish market (~2024).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import List


class ComponentCategory(str, Enum):
    CPU = "CPU"
    GPU = "GPU"
    RAM = "RAM"
    STORAGE = "Storage"


@dataclass
class Component:
    id: str
    name: str
    category: ComponentCategory
    base_price: float  # SEK
    # Plain text fragments (lowercased) that strongly indicate this component
    aliases: List[str] = field(default_factory=list)
    # Regex patterns (case-insensitive) – matched against normalised listing text
    patterns: List[str] = field(default_factory=list)


def _c(id_, name, category, price, aliases, patterns=None) -> Component:
    return Component(
        id=id_,
        name=name,
        category=category,
        base_price=float(price),
        aliases=[a.lower() for a in aliases],
        patterns=patterns or [],
    )


# ---------------------------------------------------------------------------
# GPUs — NVIDIA
# ---------------------------------------------------------------------------
_GPUS_NVIDIA: List[Component] = [
    _c("gpu_rtx_4090",    "NVIDIA RTX 4090",       ComponentCategory.GPU, 17000,
       ["rtx 4090", "rtx4090", "4090"],
       [r"\brtx\s*4090\b"]),

    _c("gpu_rtx_4080s",   "NVIDIA RTX 4080 Super", ComponentCategory.GPU, 11000,
       ["rtx 4080 super", "rtx4080super", "4080 super"],
       [r"\brtx\s*4080\s*super\b"]),

    _c("gpu_rtx_4080",    "NVIDIA RTX 4080",       ComponentCategory.GPU, 10000,
       ["rtx 4080", "rtx4080", "4080"],
       [r"\brtx\s*4080\b"]),

    _c("gpu_rtx_4070tis", "NVIDIA RTX 4070 Ti Super", ComponentCategory.GPU, 8500,
       ["rtx 4070 ti super", "4070 ti super", "4070tis"],
       [r"\brtx\s*4070\s*ti\s*super\b"]),

    _c("gpu_rtx_4070ti",  "NVIDIA RTX 4070 Ti",    ComponentCategory.GPU, 7500,
       ["rtx 4070 ti", "rtx4070ti", "4070 ti"],
       [r"\brtx\s*4070\s*ti\b"]),

    _c("gpu_rtx_4070s",   "NVIDIA RTX 4070 Super",  ComponentCategory.GPU, 6000,
       ["rtx 4070 super", "4070 super"],
       [r"\brtx\s*4070\s*super\b"]),

    _c("gpu_rtx_4070",    "NVIDIA RTX 4070",        ComponentCategory.GPU, 5000,
       ["rtx 4070", "rtx4070", "4070"],
       [r"\brtx\s*4070\b"]),

    _c("gpu_rtx_4060ti",  "NVIDIA RTX 4060 Ti",     ComponentCategory.GPU, 4200,
       ["rtx 4060 ti", "rtx4060ti", "4060 ti"],
       [r"\brtx\s*4060\s*ti\b"]),

    _c("gpu_rtx_4060",    "NVIDIA RTX 4060",        ComponentCategory.GPU, 2800,
       ["rtx 4060", "rtx4060", "4060"],
       [r"\brtx\s*4060\b"]),

    _c("gpu_rtx_3090ti",  "NVIDIA RTX 3090 Ti",     ComponentCategory.GPU, 7500,
       ["rtx 3090 ti", "3090 ti"],
       [r"\brtx\s*3090\s*ti\b"]),

    _c("gpu_rtx_3090",    "NVIDIA RTX 3090",        ComponentCategory.GPU, 6000,
       ["rtx 3090", "rtx3090", "3090"],
       [r"\brtx\s*3090\b"]),

    _c("gpu_rtx_3080ti",  "NVIDIA RTX 3080 Ti",     ComponentCategory.GPU, 5500,
       ["rtx 3080 ti", "3080 ti"],
       [r"\brtx\s*3080\s*ti\b"]),

    _c("gpu_rtx_3080_12", "NVIDIA RTX 3080 12GB",   ComponentCategory.GPU, 4800,
       ["rtx 3080 12gb", "3080 12gb"],
       [r"\brtx\s*3080\s*12\s*gb\b"]),

    _c("gpu_rtx_3080",    "NVIDIA RTX 3080",        ComponentCategory.GPU, 4200,
       ["rtx 3080", "rtx3080", "3080"],
       [r"\brtx\s*3080\b"]),

    _c("gpu_rtx_3070ti",  "NVIDIA RTX 3070 Ti",     ComponentCategory.GPU, 3500,
       ["rtx 3070 ti", "3070 ti"],
       [r"\brtx\s*3070\s*ti\b"]),

    _c("gpu_rtx_3070",    "NVIDIA RTX 3070",        ComponentCategory.GPU, 3000,
       ["rtx 3070", "rtx3070", "3070"],
       [r"\brtx\s*3070\b"]),

    _c("gpu_rtx_3060ti",  "NVIDIA RTX 3060 Ti",     ComponentCategory.GPU, 2400,
       ["rtx 3060 ti", "rtx3060ti", "3060 ti"],
       [r"\brtx\s*3060\s*ti\b"]),

    _c("gpu_rtx_3060",    "NVIDIA RTX 3060",        ComponentCategory.GPU, 1800,
       ["rtx 3060", "rtx3060", "3060"],
       [r"\brtx\s*3060\b"]),

    _c("gpu_rtx_3050",    "NVIDIA RTX 3050",        ComponentCategory.GPU, 1400,
       ["rtx 3050", "rtx3050", "3050"],
       [r"\brtx\s*3050\b"]),

    _c("gpu_rtx_2080ti",  "NVIDIA RTX 2080 Ti",     ComponentCategory.GPU, 3000,
       ["rtx 2080 ti", "2080 ti"],
       [r"\brtx\s*2080\s*ti\b"]),

    _c("gpu_rtx_2080s",   "NVIDIA RTX 2080 Super",  ComponentCategory.GPU, 2000,
       ["rtx 2080 super", "2080 super"],
       [r"\brtx\s*2080\s*super\b"]),

    _c("gpu_rtx_2080",    "NVIDIA RTX 2080",        ComponentCategory.GPU, 1800,
       ["rtx 2080", "rtx2080", "2080"],
       [r"\brtx\s*2080\b"]),

    _c("gpu_rtx_2070s",   "NVIDIA RTX 2070 Super",  ComponentCategory.GPU, 1500,
       ["rtx 2070 super", "2070 super"],
       [r"\brtx\s*2070\s*super\b"]),

    _c("gpu_rtx_2070",    "NVIDIA RTX 2070",        ComponentCategory.GPU, 1300,
       ["rtx 2070", "rtx2070", "2070"],
       [r"\brtx\s*2070\b"]),

    _c("gpu_rtx_2060s",   "NVIDIA RTX 2060 Super",  ComponentCategory.GPU, 1100,
       ["rtx 2060 super", "2060 super"],
       [r"\brtx\s*2060\s*super\b"]),

    _c("gpu_rtx_2060",    "NVIDIA RTX 2060",        ComponentCategory.GPU, 900,
       ["rtx 2060", "rtx2060", "2060"],
       [r"\brtx\s*2060\b"]),

    _c("gpu_gtx_1080ti",  "NVIDIA GTX 1080 Ti",     ComponentCategory.GPU, 900,
       ["gtx 1080 ti", "1080 ti"],
       [r"\bgtx\s*1080\s*ti\b"]),

    _c("gpu_gtx_1080",    "NVIDIA GTX 1080",        ComponentCategory.GPU, 700,
       ["gtx 1080", "gtx1080", "1080"],
       [r"\bgtx\s*1080\b"]),

    _c("gpu_gtx_1070ti",  "NVIDIA GTX 1070 Ti",     ComponentCategory.GPU, 550,
       ["gtx 1070 ti", "1070 ti"],
       [r"\bgtx\s*1070\s*ti\b"]),

    _c("gpu_gtx_1070",    "NVIDIA GTX 1070",        ComponentCategory.GPU, 450,
       ["gtx 1070", "gtx1070", "1070"],
       [r"\bgtx\s*1070\b"]),

    _c("gpu_gtx_1660ti",  "NVIDIA GTX 1660 Ti",     ComponentCategory.GPU, 800,
       ["gtx 1660 ti", "1660 ti"],
       [r"\bgtx\s*1660\s*ti\b"]),

    _c("gpu_gtx_1660s",   "NVIDIA GTX 1660 Super",  ComponentCategory.GPU, 700,
       ["gtx 1660 super", "1660 super"],
       [r"\bgtx\s*1660\s*super\b"]),

    _c("gpu_gtx_1660",    "NVIDIA GTX 1660",        ComponentCategory.GPU, 600,
       ["gtx 1660", "gtx1660", "1660"],
       [r"\bgtx\s*1660\b"]),

    _c("gpu_gtx_1650s",   "NVIDIA GTX 1650 Super",  ComponentCategory.GPU, 500,
       ["gtx 1650 super", "1650 super"],
       [r"\bgtx\s*1650\s*super\b"]),

    _c("gpu_gtx_1650",    "NVIDIA GTX 1650",        ComponentCategory.GPU, 400,
       ["gtx 1650", "gtx1650", "1650"],
       [r"\bgtx\s*1650\b"]),

    _c("gpu_gtx_1060",    "NVIDIA GTX 1060",        ComponentCategory.GPU, 350,
       ["gtx 1060", "gtx1060", "1060"],
       [r"\bgtx\s*1060\b"]),
]

# ---------------------------------------------------------------------------
# GPUs — AMD
# ---------------------------------------------------------------------------
_GPUS_AMD: List[Component] = [
    _c("gpu_rx_7900xtx",  "AMD RX 7900 XTX",       ComponentCategory.GPU, 9500,
       ["rx 7900 xtx", "7900 xtx", "rx7900xtx"],
       [r"\brx\s*7900\s*xtx\b"]),

    _c("gpu_rx_7900xt",   "AMD RX 7900 XT",        ComponentCategory.GPU, 8000,
       ["rx 7900 xt", "7900 xt"],
       [r"\brx\s*7900\s*xt\b"]),

    _c("gpu_rx_7800xt",   "AMD RX 7800 XT",        ComponentCategory.GPU, 4500,
       ["rx 7800 xt", "7800 xt"],
       [r"\brx\s*7800\s*xt\b"]),

    _c("gpu_rx_7700xt",   "AMD RX 7700 XT",        ComponentCategory.GPU, 3800,
       ["rx 7700 xt", "7700 xt"],
       [r"\brx\s*7700\s*xt\b"]),

    _c("gpu_rx_7600",     "AMD RX 7600",           ComponentCategory.GPU, 2500,
       ["rx 7600", "7600"],
       [r"\brx\s*7600\b"]),

    _c("gpu_rx_6900xt",   "AMD RX 6900 XT",        ComponentCategory.GPU, 4000,
       ["rx 6900 xt", "6900 xt"],
       [r"\brx\s*6900\s*xt\b"]),

    _c("gpu_rx_6800xt",   "AMD RX 6800 XT",        ComponentCategory.GPU, 3200,
       ["rx 6800 xt", "6800 xt"],
       [r"\brx\s*6800\s*xt\b"]),

    _c("gpu_rx_6800",     "AMD RX 6800",           ComponentCategory.GPU, 2800,
       ["rx 6800", "6800"],
       [r"\brx\s*6800\b"]),

    _c("gpu_rx_6750xt",   "AMD RX 6750 XT",        ComponentCategory.GPU, 2500,
       ["rx 6750 xt", "6750 xt"],
       [r"\brx\s*6750\s*xt\b"]),

    _c("gpu_rx_6700xt",   "AMD RX 6700 XT",        ComponentCategory.GPU, 2200,
       ["rx 6700 xt", "6700 xt"],
       [r"\brx\s*6700\s*xt\b"]),

    _c("gpu_rx_6650xt",   "AMD RX 6650 XT",        ComponentCategory.GPU, 1600,
       ["rx 6650 xt", "6650 xt"],
       [r"\brx\s*6650\s*xt\b"]),

    _c("gpu_rx_6600xt",   "AMD RX 6600 XT",        ComponentCategory.GPU, 1400,
       ["rx 6600 xt", "6600 xt"],
       [r"\brx\s*6600\s*xt\b"]),

    _c("gpu_rx_6600",     "AMD RX 6600",           ComponentCategory.GPU, 1200,
       ["rx 6600", "6600"],
       [r"\brx\s*6600\b"]),

    _c("gpu_rx_5700xt",   "AMD RX 5700 XT",        ComponentCategory.GPU, 1100,
       ["rx 5700 xt", "5700 xt"],
       [r"\brx\s*5700\s*xt\b"]),

    _c("gpu_rx_5700",     "AMD RX 5700",           ComponentCategory.GPU, 900,
       ["rx 5700", "5700"],
       [r"\brx\s*5700\b"]),

    _c("gpu_rx_5600xt",   "AMD RX 5600 XT",        ComponentCategory.GPU, 750,
       ["rx 5600 xt", "5600 xt"],
       [r"\brx\s*5600\s*xt\b"]),

    _c("gpu_rx_580",      "AMD RX 580",            ComponentCategory.GPU, 350,
       ["rx 580", "580"],
       [r"\brx\s*580\b"]),
]

# ---------------------------------------------------------------------------
# CPUs — Intel
# ---------------------------------------------------------------------------
_CPUS_INTEL: List[Component] = [
    _c("cpu_i9_14900k",  "Intel Core i9-14900K",  ComponentCategory.CPU, 5500,
       ["i9-14900k", "i9 14900k", "14900k"],
       [r"\bi9[-\s]*14900k[sf]?\b"]),

    _c("cpu_i9_13900k",  "Intel Core i9-13900K",  ComponentCategory.CPU, 4800,
       ["i9-13900k", "i9 13900k", "13900k"],
       [r"\bi9[-\s]*13900k[sf]?\b"]),

    _c("cpu_i9_12900k",  "Intel Core i9-12900K",  ComponentCategory.CPU, 3500,
       ["i9-12900k", "i9 12900k", "12900k"],
       [r"\bi9[-\s]*12900k[sf]?\b"]),

    _c("cpu_i9_11900k",  "Intel Core i9-11900K",  ComponentCategory.CPU, 2800,
       ["i9-11900k", "i9 11900k", "11900k"],
       [r"\bi9[-\s]*11900k?\b"]),

    _c("cpu_i9_10900k",  "Intel Core i9-10900K",  ComponentCategory.CPU, 2500,
       ["i9-10900k", "i9 10900k", "10900k"],
       [r"\bi9[-\s]*10900k?\b"]),

    _c("cpu_i7_14700k",  "Intel Core i7-14700K",  ComponentCategory.CPU, 4000,
       ["i7-14700k", "i7 14700k", "14700k"],
       [r"\bi7[-\s]*14700k[f]?\b"]),

    _c("cpu_i7_13700k",  "Intel Core i7-13700K",  ComponentCategory.CPU, 3500,
       ["i7-13700k", "i7 13700k", "13700k"],
       [r"\bi7[-\s]*13700k[f]?\b"]),

    _c("cpu_i7_12700k",  "Intel Core i7-12700K",  ComponentCategory.CPU, 2800,
       ["i7-12700k", "i7 12700k", "12700k"],
       [r"\bi7[-\s]*12700k[f]?\b"]),

    _c("cpu_i7_12700",   "Intel Core i7-12700",   ComponentCategory.CPU, 2200,
       ["i7-12700", "i7 12700", "12700"],
       [r"\bi7[-\s]*12700\b"]),

    _c("cpu_i7_11700k",  "Intel Core i7-11700K",  ComponentCategory.CPU, 1800,
       ["i7-11700k", "i7 11700k", "11700k"],
       [r"\bi7[-\s]*11700k?\b"]),

    _c("cpu_i7_10700k",  "Intel Core i7-10700K",  ComponentCategory.CPU, 1800,
       ["i7-10700k", "i7 10700k", "10700k"],
       [r"\bi7[-\s]*10700k?\b"]),

    _c("cpu_i7_10700",   "Intel Core i7-10700",   ComponentCategory.CPU, 1400,
       ["i7-10700", "i7 10700", "10700"],
       [r"\bi7[-\s]*10700\b"]),

    _c("cpu_i7_9700k",   "Intel Core i7-9700K",   ComponentCategory.CPU, 1200,
       ["i7-9700k", "i7 9700k", "9700k"],
       [r"\bi7[-\s]*9700k?\b"]),

    _c("cpu_i5_14600k",  "Intel Core i5-14600K",  ComponentCategory.CPU, 2800,
       ["i5-14600k", "i5 14600k", "14600k"],
       [r"\bi5[-\s]*14600k[f]?\b"]),

    _c("cpu_i5_13600k",  "Intel Core i5-13600K",  ComponentCategory.CPU, 2400,
       ["i5-13600k", "i5 13600k", "13600k"],
       [r"\bi5[-\s]*13600k[f]?\b"]),

    _c("cpu_i5_12600k",  "Intel Core i5-12600K",  ComponentCategory.CPU, 1900,
       ["i5-12600k", "i5 12600k", "12600k"],
       [r"\bi5[-\s]*12600k[f]?\b"]),

    _c("cpu_i5_12400",   "Intel Core i5-12400",   ComponentCategory.CPU, 1500,
       ["i5-12400", "i5 12400", "12400"],
       [r"\bi5[-\s]*12400[f]?\b"]),

    _c("cpu_i5_11600k",  "Intel Core i5-11600K",  ComponentCategory.CPU, 1400,
       ["i5-11600k", "i5 11600k", "11600k"],
       [r"\bi5[-\s]*11600k?\b"]),

    _c("cpu_i5_10600k",  "Intel Core i5-10600K",  ComponentCategory.CPU, 1200,
       ["i5-10600k", "i5 10600k", "10600k"],
       [r"\bi5[-\s]*10600k?\b"]),

    _c("cpu_i5_10400",   "Intel Core i5-10400",   ComponentCategory.CPU, 900,
       ["i5-10400", "i5 10400", "10400"],
       [r"\bi5[-\s]*10400[f]?\b"]),

    _c("cpu_i5_9600k",   "Intel Core i5-9600K",   ComponentCategory.CPU, 800,
       ["i5-9600k", "i5 9600k", "9600k"],
       [r"\bi5[-\s]*9600k?\b"]),

    _c("cpu_i3_12100",   "Intel Core i3-12100",   ComponentCategory.CPU, 900,
       ["i3-12100", "i3 12100", "12100"],
       [r"\bi3[-\s]*12100[f]?\b"]),

    _c("cpu_i3_10100",   "Intel Core i3-10100",   ComponentCategory.CPU, 600,
       ["i3-10100", "i3 10100", "10100"],
       [r"\bi3[-\s]*10100[f]?\b"]),
]

# ---------------------------------------------------------------------------
# CPUs — AMD Ryzen
# ---------------------------------------------------------------------------
_CPUS_AMD: List[Component] = [
    _c("cpu_r9_7950x",   "AMD Ryzen 9 7950X",     ComponentCategory.CPU, 6500,
       ["ryzen 9 7950x", "r9 7950x", "7950x"],
       [r"\br(?:yzen)?\s*9\s*7950x\b"]),

    _c("cpu_r9_7900x",   "AMD Ryzen 9 7900X",     ComponentCategory.CPU, 4500,
       ["ryzen 9 7900x", "r9 7900x", "7900x"],
       [r"\br(?:yzen)?\s*9\s*7900x\b"]),

    _c("cpu_r9_5950x",   "AMD Ryzen 9 5950X",     ComponentCategory.CPU, 4000,
       ["ryzen 9 5950x", "r9 5950x", "5950x"],
       [r"\br(?:yzen)?\s*9\s*5950x\b"]),

    _c("cpu_r9_5900x",   "AMD Ryzen 9 5900X",     ComponentCategory.CPU, 2800,
       ["ryzen 9 5900x", "r9 5900x", "5900x"],
       [r"\br(?:yzen)?\s*9\s*5900x\b"]),

    _c("cpu_r9_3900x",   "AMD Ryzen 9 3900X",     ComponentCategory.CPU, 1800,
       ["ryzen 9 3900x", "r9 3900x", "3900x"],
       [r"\br(?:yzen)?\s*9\s*3900x\b"]),

    _c("cpu_r7_7700x",   "AMD Ryzen 7 7700X",     ComponentCategory.CPU, 3200,
       ["ryzen 7 7700x", "r7 7700x", "7700x"],
       [r"\br(?:yzen)?\s*7\s*7700x\b"]),

    _c("cpu_r7_5800x3d", "AMD Ryzen 7 5800X3D",   ComponentCategory.CPU, 3000,
       ["ryzen 7 5800x3d", "r7 5800x3d", "5800x3d"],
       [r"\br(?:yzen)?\s*7\s*5800x3d\b"]),

    _c("cpu_r7_5800x",   "AMD Ryzen 7 5800X",     ComponentCategory.CPU, 2000,
       ["ryzen 7 5800x", "r7 5800x", "5800x"],
       [r"\br(?:yzen)?\s*7\s*5800x\b"]),

    _c("cpu_r7_5700x",   "AMD Ryzen 7 5700X",     ComponentCategory.CPU, 1600,
       ["ryzen 7 5700x", "r7 5700x", "5700x"],
       [r"\br(?:yzen)?\s*7\s*5700x\b"]),

    _c("cpu_r7_3700x",   "AMD Ryzen 7 3700X",     ComponentCategory.CPU, 1200,
       ["ryzen 7 3700x", "r7 3700x", "3700x"],
       [r"\br(?:yzen)?\s*7\s*3700x\b"]),

    _c("cpu_r5_7600x",   "AMD Ryzen 5 7600X",     ComponentCategory.CPU, 2200,
       ["ryzen 5 7600x", "r5 7600x", "7600x"],
       [r"\br(?:yzen)?\s*5\s*7600x\b"]),

    _c("cpu_r5_5600x",   "AMD Ryzen 5 5600X",     ComponentCategory.CPU, 1400,
       ["ryzen 5 5600x", "r5 5600x", "5600x"],
       [r"\br(?:yzen)?\s*5\s*5600x\b"]),

    _c("cpu_r5_5600",    "AMD Ryzen 5 5600",      ComponentCategory.CPU, 1100,
       ["ryzen 5 5600", "r5 5600", "5600"],
       [r"\br(?:yzen)?\s*5\s*5600\b"]),

    _c("cpu_r5_3600",    "AMD Ryzen 5 3600",      ComponentCategory.CPU, 700,
       ["ryzen 5 3600", "r5 3600", "3600"],
       [r"\br(?:yzen)?\s*5\s*3600\b"]),

    _c("cpu_r5_3600x",   "AMD Ryzen 5 3600X",     ComponentCategory.CPU, 800,
       ["ryzen 5 3600x", "r5 3600x", "3600x"],
       [r"\br(?:yzen)?\s*5\s*3600x\b"]),
]

# ---------------------------------------------------------------------------
# RAM — matched by capacity + type via dedicated regex in the matcher
# ---------------------------------------------------------------------------
_RAM: List[Component] = [
    _c("ram_8gb_ddr4",   "8GB DDR4 RAM",          ComponentCategory.RAM, 250,
       ["8gb ddr4", "8 gb ddr4"],
       [r"\b8\s*gb\s*ddr4\b"]),

    _c("ram_16gb_ddr4",  "16GB DDR4 RAM",         ComponentCategory.RAM, 450,
       ["16gb ddr4", "16 gb ddr4"],
       [r"\b16\s*gb\s*ddr4\b"]),

    _c("ram_32gb_ddr4",  "32GB DDR4 RAM",         ComponentCategory.RAM, 850,
       ["32gb ddr4", "32 gb ddr4"],
       [r"\b32\s*gb\s*ddr4\b"]),

    _c("ram_64gb_ddr4",  "64GB DDR4 RAM",         ComponentCategory.RAM, 1600,
       ["64gb ddr4", "64 gb ddr4"],
       [r"\b64\s*gb\s*ddr4\b"]),

    _c("ram_8gb_ddr5",   "8GB DDR5 RAM",          ComponentCategory.RAM, 350,
       ["8gb ddr5", "8 gb ddr5"],
       [r"\b8\s*gb\s*ddr5\b"]),

    _c("ram_16gb_ddr5",  "16GB DDR5 RAM",         ComponentCategory.RAM, 600,
       ["16gb ddr5", "16 gb ddr5"],
       [r"\b16\s*gb\s*ddr5\b"]),

    _c("ram_32gb_ddr5",  "32GB DDR5 RAM",         ComponentCategory.RAM, 1100,
       ["32gb ddr5", "32 gb ddr5"],
       [r"\b32\s*gb\s*ddr5\b"]),

    _c("ram_64gb_ddr5",  "64GB DDR5 RAM",         ComponentCategory.RAM, 2200,
       ["64gb ddr5", "64 gb ddr5"],
       [r"\b64\s*gb\s*ddr5\b"]),

    # Generic (no DDR type mentioned) — lower priority
    _c("ram_8gb",        "8GB RAM",               ComponentCategory.RAM, 250,
       ["8gb ram", "8 gb ram", "8gb minne"],
       [r"\b8\s*gb\s*(?:ram|minne)\b"]),

    _c("ram_16gb",       "16GB RAM",              ComponentCategory.RAM, 450,
       ["16gb ram", "16 gb ram", "16gb minne", "16 gb minne"],
       [r"\b16\s*gb\s*(?:ram|minne)\b"]),

    _c("ram_32gb",       "32GB RAM",              ComponentCategory.RAM, 850,
       ["32gb ram", "32 gb ram", "32gb minne", "32 gb minne"],
       [r"\b32\s*gb\s*(?:ram|minne)\b"]),

    _c("ram_64gb",       "64GB RAM",              ComponentCategory.RAM, 1600,
       ["64gb ram", "64 gb ram", "64gb minne", "64 gb minne"],
       [r"\b64\s*gb\s*(?:ram|minne)\b"]),
]

# ---------------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------------
_STORAGE: List[Component] = [
    # NVMe SSDs
    _c("ssd_nvme_256",   "256GB NVMe SSD",        ComponentCategory.STORAGE, 300,
       ["256gb nvme", "256 gb nvme", "256gb m.2"],
       [r"\b256\s*gb\s*(?:nvme|m\.?2)\b"]),

    _c("ssd_nvme_512",   "512GB NVMe SSD",        ComponentCategory.STORAGE, 500,
       ["512gb nvme", "512 gb nvme", "512gb m.2"],
       [r"\b512\s*gb\s*(?:nvme|m\.?2)\b"]),

    _c("ssd_nvme_1tb",   "1TB NVMe SSD",          ComponentCategory.STORAGE, 800,
       ["1tb nvme", "1 tb nvme", "1tb m.2"],
       [r"\b1\s*tb\s*(?:nvme|m\.?2)\b"]),

    _c("ssd_nvme_2tb",   "2TB NVMe SSD",          ComponentCategory.STORAGE, 1400,
       ["2tb nvme", "2 tb nvme", "2tb m.2"],
       [r"\b2\s*tb\s*(?:nvme|m\.?2)\b"]),

    _c("ssd_nvme_4tb",   "4TB NVMe SSD",          ComponentCategory.STORAGE, 2800,
       ["4tb nvme", "4 tb nvme", "4tb m.2"],
       [r"\b4\s*tb\s*(?:nvme|m\.?2)\b"]),

    # SATA SSDs
    _c("ssd_sata_256",   "256GB SATA SSD",        ComponentCategory.STORAGE, 220,
       ["256gb ssd", "256 gb ssd"],
       [r"\b256\s*gb\s*ssd\b"]),

    _c("ssd_sata_512",   "512GB SATA SSD",        ComponentCategory.STORAGE, 380,
       ["512gb ssd", "512 gb ssd"],
       [r"\b512\s*gb\s*ssd\b"]),

    _c("ssd_sata_1tb",   "1TB SATA SSD",          ComponentCategory.STORAGE, 650,
       ["1tb ssd", "1 tb ssd"],
       [r"\b1\s*tb\s*ssd\b"]),

    _c("ssd_sata_2tb",   "2TB SATA SSD",          ComponentCategory.STORAGE, 1100,
       ["2tb ssd", "2 tb ssd"],
       [r"\b2\s*tb\s*ssd\b"]),

    _c("ssd_sata_4tb",   "4TB SATA SSD",          ComponentCategory.STORAGE, 2200,
       ["4tb ssd", "4 tb ssd"],
       [r"\b4\s*tb\s*ssd\b"]),

    # HDDs
    _c("hdd_500gb",      "500GB HDD",             ComponentCategory.STORAGE, 150,
       ["500gb hdd", "500 gb hdd"],
       [r"\b500\s*gb\s*hdd\b"]),

    _c("hdd_1tb",        "1TB HDD",               ComponentCategory.STORAGE, 280,
       ["1tb hdd", "1 tb hdd"],
       [r"\b1\s*tb\s*hdd\b"]),

    _c("hdd_2tb",        "2TB HDD",               ComponentCategory.STORAGE, 450,
       ["2tb hdd", "2 tb hdd"],
       [r"\b2\s*tb\s*hdd\b"]),

    _c("hdd_4tb",        "4TB HDD",               ComponentCategory.STORAGE, 750,
       ["4tb hdd", "4 tb hdd"],
       [r"\b4\s*tb\s*hdd\b"]),

    _c("hdd_8tb",        "8TB HDD",               ComponentCategory.STORAGE, 1400,
       ["8tb hdd", "8 tb hdd"],
       [r"\b8\s*tb\s*hdd\b"]),
]

# ---------------------------------------------------------------------------
# Master list, ordered so more-specific variants (Ti, Super, XT) come FIRST
# so that "RTX 3080 Ti" matches before plain "RTX 3080".
# ---------------------------------------------------------------------------
ALL_COMPONENTS: List[Component] = (
    _GPUS_NVIDIA + _GPUS_AMD + _CPUS_INTEL + _CPUS_AMD + _RAM + _STORAGE
)

COMPONENT_BY_ID: dict[str, Component] = {c.id: c for c in ALL_COMPONENTS}
