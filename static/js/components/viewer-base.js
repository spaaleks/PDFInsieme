import { PdfRenderer } from "./pdf-renderer.js";
export function bootViewerBase({ pdfUrl, room, socket, selectors, onNumPages }) {
    const containerEl = document.getElementById(selectors.container);
    const canvas = document.getElementById(selectors.canvas);
    const pageLabel = document.getElementById(selectors.pageLabel);

    const renderer = new PdfRenderer(pdfUrl);
    let currentPage = 1;
    let lastReportedDoc = null;
    let lastReportedNum = null;

    async function renderPage(n) {
        await renderer.renderPage(n, canvas, containerEl, pageLabel, "");
    }

    let rT = null;
    function schedule() { clearTimeout(rT); rT = setTimeout(() => renderPage(currentPage), 80); }
    if (window.ResizeObserver) new ResizeObserver(schedule).observe(containerEl);
    window.addEventListener("resize", schedule, { passive: true });

    async function load(url) {
        if (!url || typeof pdfjsLib === "undefined") return;
        renderer.cancelActive(); renderer.renderSeq = 0; renderer.pdfDoc = null; renderer.numPages = null;
        await renderer.ensurePdf();
        const pages = renderer.numPages;
        onNumPages?.(pages);
        if (typeof pages === "number" && pages > 0 && (url !== lastReportedDoc || pages !== lastReportedNum)) {
            lastReportedDoc = url;
            lastReportedNum = pages;
            socket.emit("report_num_pages", { room, num_pages: pages });
        }
        await renderPage(currentPage);
        requestAnimationFrame(schedule);
    }

    socket.emit("join", { room });
    socket.on("sync", (d) => { currentPage = d.current_page || 1; onNumPages?.(d.num_pages); renderPage(currentPage); });
    socket.on("reset", (_) => { currentPage = 1; renderPage(currentPage); });
    socket.on("pdf_changed", (d) => {
        if (d?.url) {
            currentPage = 1;
            load(d.url).then(() => {
                if (typeof onFirstUpload === "function" && !sessionStorage.getItem(firstUploadKey)) {
                    sessionStorage.setItem(firstUploadKey, "1");
                    try { onFirstUpload(); } catch (_) { }
                }
            });
        }
    });

    load(pdfUrl);

    return { containerEl, canvas, getPage: () => currentPage, renderPage, load, renderer };
}
