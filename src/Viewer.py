from PyQt6.QtCore import QRectF, Qt, QPointF
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsView,
)


class SyncedImageViewer(QGraphicsView):

    def __init__(self, pixmap, title, parent=None):
        super().__init__(parent)
        self.setRenderHint(self.renderHints() | self.renderHints())
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)

        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)

        self.pixmap_item = QGraphicsPixmapItem(pixmap)
        self.scene.addItem(self.pixmap_item)

        self.title = title
        self.file_name = None
        self.other_views = []
        self.is_selecting = False
        self.selection_start = None

        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            url = event.mimeData().urls()[0]
            file_path = url.toLocalFile()
            self.load_image(file_path)
            event.acceptProposedAction()
        else:
            event.ignore()

    def load_image(self, file_path: str):
        """Load image from file path (supports tiff, tif, png, jpg, etc.) with astro autostretch for TIFF."""
        self.file_name = file_path.split("/")[-1] if "/" in file_path else file_path.split("\\")[-1]
        if file_path.lower().endswith(('.tiff', '.tif')):
            import tifffile
            import numpy as np
            image_data = tifffile.imread(file_path)
            # Astro autostretch: scale percentiles to 0-255 (1%–99%)
            if image_data.dtype != np.uint8:
                vmin = np.nanpercentile(image_data, 1)
                vmax = np.nanpercentile(image_data, 99)
                if vmax - vmin < 1e-6:
                    vmax = vmin + 1
                image_data = np.clip((image_data - vmin) / (vmax - vmin), 0, 1)
                image_data = (image_data * 255).astype(np.uint8)
            if image_data.ndim == 2:  # Grayscale
                height, width = image_data.shape
                bytes_per_line = width
                image = QImage(
                    image_data.data,
                    width,
                    height,
                    bytes_per_line,
                    QImage.Format.Format_Grayscale8,
                )
            elif image_data.ndim == 3 and image_data.shape[2] in (3, 4):  # RGB or RGBA
                height, width, channels = image_data.shape
                if channels == 4:
                    image_data = image_data[:, :, :3]  # Drop alpha for display
                # Stretch each channel independently
                stretched = np.empty_like(image_data)
                for c in range(3):
                    vmin = np.nanpercentile(image_data[..., c], 1)
                    vmax = np.nanpercentile(image_data[..., c], 99)
                    if vmax - vmin < 1e-6:
                        vmax = vmin + 1
                    stretched[..., c] = np.clip((image_data[..., c] - vmin) / (vmax - vmin), 0, 1) * 255
                image_data = stretched.astype(np.uint8)
                bytes_per_line = 3 * width
                image = QImage(
                    image_data.data,
                    width,
                    height,
                    bytes_per_line,
                    QImage.Format.Format_RGB888,
                )
            else:
                return  # Unsupported format
            pixmap = QPixmap.fromImage(image)
        else:
            pixmap = QPixmap(file_path)
        if not pixmap.isNull():
            self.pixmap_item.setPixmap(pixmap)
            self.fitInView(self.pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)
        self.viewport().update()

    def paintEvent(self, event):
        super().paintEvent(event)
        # Overlay file name
        if self.file_name:
            from PyQt6.QtGui import QPainter, QColor, QFont
            painter = QPainter(self.viewport())
            painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            painter.setPen(QColor(255,255,255))
            painter.setFont(QFont("Arial", 12, QFont.Weight.Bold))
            rect = self.viewport().rect()
            painter.setBrush(QColor(0,0,0,160))
            text = self.file_name
            # Draw background rectangle for text
            metrics = painter.fontMetrics()
            text_width = metrics.horizontalAdvance(text)
            text_height = metrics.height()
            margin = 6
            painter.setBrush(QColor(0,0,0,160))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRect(0, 0, text_width + 2*margin, text_height + 2*margin)
            painter.setPen(QColor(255,255,255))
            painter.drawText(margin, text_height + margin//2, text)
            painter.end()

    def link_views(self, other_views):
        """Link this view with others for synchronized zooming"""
        self.other_views = other_views

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.is_selecting = True
            self.selection_start = self.mapToScene(event.pos())
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.is_selecting:
            self.is_selecting = False
            selection_end = self.mapToScene(event.pos())

            if self.selection_start and selection_end:
                # Create rectangle from selection
                rect = QRectF(self.selection_start, selection_end).normalized()

                # Zoom both views to this rectangle
                if rect.width() > 10 and rect.height() > 10:
                    self.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)
                    for view in self.other_views:
                        view.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)

        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        """Synchronized zoom with mouse wheel and preserve relative position in all views (simplified and fixed)"""
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        # Get the position of the cursor in the viewport and as a fraction
        cursor_pos = event.position() if hasattr(event, 'position') else event.posF() if hasattr(event, 'posF') else event.pos()
        cursor_point = cursor_pos.toPoint() if hasattr(cursor_pos, 'toPoint') else cursor_pos
        viewport_size = self.viewport().size()
        rel_x = cursor_point.x() / viewport_size.width() if viewport_size.width() > 0 else 0.5
        rel_y = cursor_point.y() / viewport_size.height() if viewport_size.height() > 0 else 0.5
        scene_pos = self.mapToScene(cursor_point)

        # Zoom this view around the cursor (AnchorUnderMouse handles centering)
        self.scale(factor, factor)

        # Synchronize other views: scale and center so the same relative position is preserved
        for view in self.other_views:
            view.scale(factor, factor)
            vsize = view.viewport().size()
            target_viewport_point = QPointF(rel_x * vsize.width(), rel_y * vsize.height())
            target_scene_pos = view.mapToScene(target_viewport_point.toPoint() if hasattr(target_viewport_point, 'toPoint') else target_viewport_point)
            delta = scene_pos - target_scene_pos
            view.centerOn(view.mapToScene(view.viewport().rect().center()) + delta)
            
    def keyPressEvent(self, event):
        """Handle keyboard shortcuts"""
        if event.key() == Qt.Key.Key_R:
            # Reset zoom
            self.resetTransform()
            for view in self.other_views:
                view.resetTransform()
        elif event.key() == Qt.Key.Key_Q:
            QApplication.quit()
        super().keyPressEvent(event)


if __name__ == "__main__":
    import sys

    app = QApplication(sys.argv)
    viewer = SyncedImageViewer(QPixmap(), "Test Viewer")
    viewer.show()
    sys.exit(app.exec())
