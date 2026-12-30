import heapq

import numpy as np
from numpy.typing import ArrayLike, NDArray
from typing_extensions import override

from pylette.src.color import Color
from pylette.src.extractors.protocol import NP_T, ColorExtractorBase
from pylette.src.extractors.registry import register
from pylette.src.types import ColorArray, ExtractionMethod


class ColorBox:
    """
    Represents a box in the RGBA color space, with associated attributes, used in the Median Cut algorithm.
    """

    def __init__(self, colors: ArrayLike):
        """
        Initializes a ColorBox with a numpy array of RGBA colors.

        Parameters:
            colors (ArrayLike): A numpy array of RGBA colors with shape (width * height, 4).
        """
        self.colors = np.asarray(colors, dtype=np.uint8)
        if self.colors.ndim < 2 or self.colors.shape[-1] != 4:
            raise ValueError("Invalid color array")
        self.alpha = self.colors[:, 3:4]
        self._get_min_max()

    def _get_min_max(self) -> None:
        """
        Calculates the minimum and maximum values for each color channel in the ColorBox.
        """
        self.min_channel: ColorArray = np.min(self.colors[:, :3], axis=0)
        self.max_channel: ColorArray = np.max(self.colors[:, :3], axis=0)

    def __lt__(self, other: "ColorBox") -> bool:
        """
        Compares two ColorBoxes based on their volume.

        Parameters:
            other (ColorBox): The other ColorBox to compare with.

        Returns:
        bool: True if the volume of this ColorBox is less than the volume of the other ColorBox, False otherwise.
        """
        return bool(self.size < other.size)

    @property
    def size(self) -> int:
        """
        Returns the volume of the ColorBox.

        Returns:
            np.uint64: The volume of the ColorBox.
        """
        return self.volume

    def _get_dominant_channel(self) -> int:
        """
        Determines the dominant color channel in the ColorBox.

        Returns:
            int: The index of the dominant color channel.
        """
        diff: ColorArray = self.max_channel - self.min_channel
        dominant_channel = np.argmax(diff)
        return int(dominant_channel)

    @property
    def average(self) -> ColorArray:
        """
        Calculates the average color contained in the ColorBox.

        Returns:
            np.ndarray: The average color as an array [R, G, B, A].
        """
        avg_rgb = np.mean(self.colors[:, :3], axis=0)
        avg_alpha = np.mean(self.alpha)
        if avg_rgb.shape != (3,):
            raise ValueError("Invalid number of channels in average color.")

        avg_color = np.append(avg_rgb, avg_alpha)
        return np.round(avg_color).astype(np.uint8)

    @property
    def volume(self) -> int:
        """
        Calculates the volume of the ColorBox.

        Returns:
            int: The volume of the ColorBox.
        """
        diff: ColorArray = self.max_channel - self.min_channel
        return np.prod(diff).item()

    def split(self) -> list["ColorBox"]:
        """
        Splits the ColorBox into two ColorBoxes at the median of the dominant color channel.

        Returns:
            list[ColorBox]: A list containing the two new ColorBoxes.
        """
        dominant_channel = self._get_dominant_channel()
        sort_indices = self.colors[:, dominant_channel].argsort()
        self.colors = self.colors[sort_indices]
        self.alpha = self.alpha[sort_indices]
        median_index = len(self.colors) // 2

        return [
            ColorBox(self.colors[:median_index]),
            ColorBox(self.colors[median_index:]),
        ]

    @property
    def pixel_count(self) -> int:
        """
        Returns the number of pixels in the ColorBox.

        Returns:
            int: The number of pixels in the ColorBox.
        """
        return len(self.colors)


@register(ExtractionMethod.MC)
class MedianCutExtractor(ColorExtractorBase):
    @override
    def extract(self, arr: NDArray[NP_T], palette_size: int) -> list[Color]:
        """
        Extracts a color palette using the median cut algorithm.

        Parameters:
            arr (np.ndarray): The input array.
            palette_size (int): The number of colors to extract from the image.

        Returns:
            list[Color]: A list of colors extracted from the image.
        """

        arr = self._reshape_array(arr=arr)
        valid_pixel_count = arr.shape[0]
        root = ColorBox(arr)
        # The path tuple is the box's position in the depth-first output
        # order. It gives heap ties the same first-box-wins behavior as the
        # original list scan while avoiding a full scan on every split.
        heap = [(-root.size, (), root)]
        finished: list[tuple[tuple[int, ...], ColorBox]] = []
        box_count = 1
        while box_count < palette_size and heap:
            # Only boxes with at least 2 pixels can be split; retain
            # one-pixel boxes in their output position.
            while heap and heap[0][2].pixel_count < 2:
                _, path, box = heapq.heappop(heap)
                finished.append((path, box))
            if not heap:
                break

            _, path, box = heapq.heappop(heap)
            left, right = box.split()
            heapq.heappush(heap, (-left.size, path + (0,), left))
            heapq.heappush(heap, (-right.size, path + (1,), right))
            box_count += 1

        boxes = finished + [(path, box) for _, path, box in heap]
        boxes.sort(key=lambda item: item[0])
        return [Color(tuple(map(int, box.average)), box.pixel_count / valid_pixel_count) for _, box in boxes]
