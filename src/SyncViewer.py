
import logging
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QHBoxLayout, QMainWindow, QWidget, QApplication

from Viewer import SyncedImageViewer


class SyncViewer(QMainWindow):
    """
    Docstring for SyncViewer

    A main window class for synchronized image viewing.
    If a path is provided for two images, it initializes the viewer with those images.
    If only one or no paths are provided, it initializes an empty viewer or only one image.
    Drag and dropping an image file onto the window will load it into the viewer.
    """

    def __init__(self, path1=None, path2=None):
        super().__init__()
        self.path1 = path1
        self.path2 = path2
        self.setWindowTitle("Synchronized Image Viewer")

        # Initialize two image viewers
        self.viewer1 = SyncedImageViewer(QPixmap(), "Viewer 1")
        self.viewer2 = SyncedImageViewer(QPixmap(), "Viewer 2")

        for path, viewer in [(self.path1, self.viewer1), (self.path2, self.viewer2)]:
            if path is not None:
                viewer.load_image(path)

        # Link the two viewers for synchronized zooming
        self.viewer1.link_views([self.viewer2])
        self.viewer2.link_views([self.viewer1])

        # Put the viewers side by side in the main window
        central_widget = QWidget()
        layout = QHBoxLayout()
        layout.addWidget(self.viewer1)
        layout.addWidget(self.viewer2)
        central_widget.setLayout(layout)
        self.setCentralWidget(central_widget)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event):
        logging.debug("dragEnterEvent triggered")
        if event.mimeData().hasUrls():
            logging.debug(f"dragEnterEvent: URLs detected: {[url.toLocalFile() for url in event.mimeData().urls()]}")
            event.acceptProposedAction()
        else:
            logging.debug("dragEnterEvent: No URLs detected")

    def dropEvent(self, event):
        logging.debug("dropEvent triggered")
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            logging.debug(f"dropEvent: URLs: {[url.toLocalFile() for url in urls]}")
            if len(urls) == 1:
                file_path = urls[0].toLocalFile()
                logging.debug(f"dropEvent: One file dropped: {file_path}")
                if self.viewer1.underMouse():
                    logging.debug("dropEvent: viewer1 under mouse, loading image")
                    self.viewer1.load_image(file_path)
                elif self.viewer2.underMouse():
                    logging.debug("dropEvent: viewer2 under mouse, loading image")
                    self.viewer2.load_image(file_path)
                else:
                    logging.debug("dropEvent: No viewer under mouse, loading into viewer1 by default")
                    self.viewer1.load_image(file_path)
            elif len(urls) == 2:
                logging.debug("dropEvent: Two files dropped")
                self.viewer1.load_image(urls[0].toLocalFile())
                self.viewer2.load_image(urls[1].toLocalFile())
            else:
                logging.debug("dropEvent: More than two files dropped, loading first two")
                self.viewer1.load_image(urls[0].toLocalFile())
                self.viewer2.load_image(urls[1].toLocalFile())
            event.acceptProposedAction()
        else:
            logging.debug("dropEvent: No URLs detected")

    def keyPressEvent(self, event):
        """Handle key press events for resetting views and quitting"""
        if event.key() == Qt.Key.Key_R:
            self.viewer1.resetTransform()
            self.viewer2.resetTransform()
            # Fit both views to their images
            if not self.viewer1.pixmap_item.pixmap().isNull():
                self.viewer1.fitInView(
                    self.viewer1.pixmap_item, Qt.AspectRatioMode.KeepAspectRatio
                )
            if not self.viewer2.pixmap_item.pixmap().isNull():
                self.viewer2.fitInView(
                    self.viewer2.pixmap_item, Qt.AspectRatioMode.KeepAspectRatio
                )

        elif event.key() == Qt.Key.Key_Q:
            QApplication.quit()


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.DEBUG, format='%(asctime)s %(levelname)s %(message)s')

    app = QApplication(sys.argv)

    path1 = sys.argv[1] if len(sys.argv) > 1 else None
    path2 = sys.argv[2] if len(sys.argv) > 2 else None

    window = SyncViewer(path1, path2)
    window.show()
    sys.exit(app.exec())