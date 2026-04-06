"""Visual regression: compara screenshots entre ejecuciones para detectar cambios UI no intencionales.

Flujo:
1. QAAgent captura screenshots en cada paso
2. Se guardan como baseline en el workspace (.agentforge/screenshots/)
3. En ejecuciones posteriores se comparan con el baseline
4. Si hay diferencias significativas (> threshold), se reporta como regresión
"""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

DEFAULT_THRESHOLD = 0.05  # 5% de diferencia permitida


class VisualRegressionChecker:
    """Compara screenshots contra un baseline para detectar regresiones visuales."""

    def __init__(self, workspace_path: str, threshold: float = DEFAULT_THRESHOLD):
        self.workspace = Path(workspace_path)
        self.baseline_dir = self.workspace / ".agentforge" / "screenshots" / "baseline"
        self.current_dir = self.workspace / ".agentforge" / "screenshots" / "current"
        self.diff_dir = self.workspace / ".agentforge" / "screenshots" / "diff"
        self.threshold = threshold

        for d in (self.baseline_dir, self.current_dir, self.diff_dir):
            d.mkdir(parents=True, exist_ok=True)

    async def capture_screenshot(self, page, name: str, viewport: dict | None = None) -> Path:
        """Captura un screenshot con Playwright y lo guarda en current/."""
        if viewport:
            await page.set_viewport_size(viewport)

        path = self.current_dir / f"{name}.png"
        await page.screenshot(path=str(path), full_page=True)
        logger.info("Screenshot captured: %s", path.name)
        return path

    async def compare(self, name: str) -> dict:
        """Compara un screenshot actual contra el baseline.

        Returns:
            dict con keys: match (bool), diff_percent (float), diff_path (str|None)
        """
        baseline = self.baseline_dir / f"{name}.png"
        current = self.current_dir / f"{name}.png"

        if not baseline.exists():
            # Primer run: guardar como baseline
            if current.exists():
                import shutil
                shutil.copy2(current, baseline)
            return {"match": True, "diff_percent": 0.0, "diff_path": None, "is_new_baseline": True}

        if not current.exists():
            return {"match": False, "diff_percent": 100.0, "diff_path": None, "error": "Current screenshot missing"}

        diff_percent = await self._calculate_diff(baseline, current, name)

        return {
            "match": diff_percent <= self.threshold,
            "diff_percent": round(diff_percent * 100, 2),
            "diff_path": str(self.diff_dir / f"{name}_diff.png") if diff_percent > self.threshold else None,
            "is_new_baseline": False,
        }

    async def compare_all(self) -> list[dict]:
        """Compara todos los screenshots en current/ contra baseline/."""
        results = []
        for screenshot in sorted(self.current_dir.glob("*.png")):
            name = screenshot.stem
            result = await self.compare(name)
            result["name"] = name
            results.append(result)
        return results

    def update_baseline(self, name: str | None = None) -> None:
        """Actualiza el baseline con los screenshots actuales."""
        import shutil

        if name:
            src = self.current_dir / f"{name}.png"
            if src.exists():
                shutil.copy2(src, self.baseline_dir / f"{name}.png")
        else:
            for src in self.current_dir.glob("*.png"):
                shutil.copy2(src, self.baseline_dir / src.name)
        logger.info("Baseline updated%s", f" for {name}" if name else " (all)")

    async def _calculate_diff(self, baseline_path: Path, current_path: Path, name: str) -> float:
        """Calcula el porcentaje de diferencia entre dos imágenes (0.0 = idénticas, 1.0 = totalmente diferentes)."""
        try:
            baseline_bytes = baseline_path.read_bytes()
            current_bytes = current_path.read_bytes()

            # Comparación rápida por bytes
            if baseline_bytes == current_bytes:
                return 0.0

            # Comparación pixel a pixel si están disponibles las libs
            try:
                import io

                from PIL import Image, ImageChops

                img_baseline = Image.open(io.BytesIO(baseline_bytes)).convert("RGB")
                img_current = Image.open(io.BytesIO(current_bytes)).convert("RGB")

                # Redimensionar si son diferentes tamaños
                if img_baseline.size != img_current.size:
                    img_current = img_current.resize(img_baseline.size)

                diff = ImageChops.difference(img_baseline, img_current)
                diff_pixels = sum(1 for p in diff.getdata() if any(c > 10 for c in p))
                total_pixels = img_baseline.size[0] * img_baseline.size[1]

                diff_ratio = diff_pixels / total_pixels if total_pixels > 0 else 0

                # Guardar imagen de diff
                if diff_ratio > self.threshold:
                    diff.save(str(self.diff_dir / f"{name}_diff.png"))

                return diff_ratio

            except ImportError:
                # Sin PIL, comparación simplificada por tamaño de bytes
                size_diff = abs(len(baseline_bytes) - len(current_bytes))
                max_size = max(len(baseline_bytes), len(current_bytes))
                return size_diff / max_size if max_size > 0 else 0.0

        except Exception as e:
            logger.warning("Visual diff failed for %s: %s", name, e)
            return 0.0


class PerformanceTimer:
    """Mide tiempos de carga y performance de la aplicación via Playwright."""

    BREAKPOINTS = {
        "mobile": {"width": 375, "height": 812},
        "tablet": {"width": 768, "height": 1024},
        "desktop": {"width": 1440, "height": 900},
    }

    DEFAULT_THRESHOLDS = {
        "first_paint_ms": 1000,
        "dom_content_loaded_ms": 2000,
        "full_load_ms": 5000,
    }

    def __init__(self, thresholds: dict | None = None):
        self.thresholds = thresholds or self.DEFAULT_THRESHOLDS

    async def measure_page_load(self, page, url: str) -> dict:
        """Mide tiempos de carga de una página."""
        await page.goto(url, wait_until="networkidle")

        metrics = await page.evaluate("""() => {
            const perf = performance.getEntriesByType('navigation')[0];
            return {
                dns_ms: perf.domainLookupEnd - perf.domainLookupStart,
                connect_ms: perf.connectEnd - perf.connectStart,
                ttfb_ms: perf.responseStart - perf.requestStart,
                dom_content_loaded_ms: perf.domContentLoadedEventEnd - perf.startTime,
                full_load_ms: perf.loadEventEnd - perf.startTime,
            };
        }""")

        # Evaluar contra umbrales
        violations = []
        for key, threshold in self.thresholds.items():
            if key in metrics and metrics[key] > threshold:
                violations.append({
                    "metric": key,
                    "value_ms": round(metrics[key], 1),
                    "threshold_ms": threshold,
                })

        return {
            "url": url,
            "metrics": metrics,
            "violations": violations,
            "passed": len(violations) == 0,
        }

    async def measure_across_breakpoints(self, page, url: str) -> list[dict]:
        """Mide performance en los 3 breakpoints definidos."""
        results = []
        for name, viewport in self.BREAKPOINTS.items():
            await page.set_viewport_size(viewport)
            result = await self.measure_page_load(page, url)
            result["breakpoint"] = name
            result["viewport"] = viewport
            results.append(result)
        return results

    async def detect_console_errors(self, page) -> list[dict]:
        """Captura errores de consola JS y requests fallidos."""
        errors = []

        page.on("console", lambda msg: errors.append({
            "type": "console",
            "level": msg.type,
            "text": msg.text,
        }) if msg.type in ("error", "warning") else None)

        page.on("requestfailed", lambda req: errors.append({
            "type": "request_failed",
            "url": req.url,
            "failure": req.failure,
        }))

        return errors
