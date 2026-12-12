# -*- coding: utf-8 -*-
"""
Created on Wed May 25 08:40:38 2016

@author: bgeurten
"""

import av
import pims
import numpy as np
import pygame
from PIL import Image

IMAGE_SEQUENCE_FPS = 25.0  # a folder of images carries no rate of its own
FASTEST_REPLAY, SLOWEST_REPLAY = 200, 1


class MediaHandler:
    """Video and image sequence playback handler.

    Wraps ``pims`` to provide frame-accurate access to movies,
    Norpix SEQ files, and image sequences. Manages playback state
    (play/pause, forward/reverse, FPS) and an in-memory frame buffer.

    Parameters
    ----------
    filename : str
        Path to the media file or image glob pattern.
    mode : str
        One of ``"movie"``, ``"norpix"``, or ``"image"``.
    bufferSize : int
        Maximum number of frames kept in the read-ahead buffer.
    """

    def __init__(self, filename, mode, bufferSize=2000):
        self.activeFrame = []
        self.frameNo = 0
        self.mode = mode
        self.buffer = {}
        self.bufferLog = []
        self.bufferSize = bufferSize
        self.fileName = filename

        self._run_movie = False
        self._run_forward = True
        self.t_last_frame_drawn = 0.0

        if mode == 'movie':

            self.media = pims.open(filename)
            self.length = len(self.media) - 1
            self.height, self.width, self.colorDim = self.media.frame_shape
            self.size = (self.width, self.height)
            self.fps = self._read_frame_rate()

        elif self.mode == 'norpix':
            self.media = pims.NorpixSeq(filename)
            self.length = len(self.media) - 1
            if len(self.media.frame_shape) == 2:
                self.height, self.width = self.media.frame_shape
            else:
                self.height, self.width, self.colorDim = self.media.frame_shape

            self.size = (self.width, self.height)
            self.fps = self.media.frame_rate
        elif self.mode == 'image':
            # here the programs for image list should follow
            self.media = pims.ImageSequence(filename)
            self.length = len(self.media) - 1
            self.height, self.width, self.colorDim = self.media.frame_shape
            self.size = (self.width, self.height)
            self.fps = IMAGE_SEQUENCE_FPS
        else:
            raise RuntimeError('MediaHandler: unknown input_device')
        self._movie_fps = self.fps

    def _read_frame_rate(self) -> float:
        """Return the rate of the video; raise if the file does not state one."""
        rate = getattr(self.media, 'frame_rate', None)
        if not rate:  # pims' second reader, used for damaged files, has no rate
            with av.open(self.fileName) as container:
                rate = container.streams.video[0].average_rate
        if not rate:
            raise ValueError("the video does not state its frame rate")
        return float(rate)

    @property
    def n_frames(self) -> int:
        """Number of pictures; ``length`` is the index of the last one."""
        return self.length + 1

    def get_frame(self) -> np.ndarray:
        period = 1.0 / self.fps * 1000
        t = pygame.time.get_ticks()
        time_diff = t - self.t_last_frame_drawn
        frame_number = self.frameNo
        if time_diff > period and self._run_movie:
            if self._run_forward:
                frame_number += 1
                self.t_last_frame_drawn = t
            else:
                frame_number -= 1
                self.t_last_frame_drawn = t
            if frame_number >= self.length or frame_number < 0:
                self._run_movie = False
        frame = self.getFrame(frame_number)
        frame = Image.fromarray(frame)
        frame = frame.convert('RGB')
        return frame



    def getFrame(self, frameNo):

        if frameNo < 0:
            frameNo = 0

        elif frameNo > self.length:
            frameNo = self.length

        # check if frame can be read from buffer    
        if frameNo in self.bufferLog:
            self.activeFrame = np.array(self.buffer[frameNo], copy=True)
            self.frameNo = frameNo
        else:

            if self.mode == 'movie':
                self.getFrameMov(frameNo)
            elif self.mode == 'norpix':
                self.getFrameNorpix(frameNo)
            elif self.mode == 'image':
                self.getFrameImage(frameNo)
            else:
                print('MediaHandler:unknown input_device')

            # delete from buffer if to large
            if len(self.bufferLog) > self.bufferSize:
                self.buffer.pop(self.bufferLog[0])
                self.bufferLog.pop(0)

            # update buffer
            self.buffer[frameNo] = np.array(self.activeFrame, copy=True)
            self.bufferLog.append(frameNo)

        return self.activeFrame

    def get_frameNo(self):
        return self.frameNo

    def getFrameMov(self, frameNo):

        self.frameNo = frameNo
        self.activeFrame = self.media.get_frame(frameNo)

    def getFrameNorpix(self, frameNo):
        self.frameNo = frameNo
        self.activeFrame = self.media.get_frame(frameNo)

    def getFrameImage(self, frameNo):
        self.frameNo = frameNo
        self.activeFrame = self.media.get_frame(frameNo)

    def get_time(self):
        return self.frameNo / self._movie_fps

    def toggle_play(self):
        self._run_movie = not self._run_movie

    def set_run_forward(self):
        self._run_forward = True

    def set_run_reverse(self):
        self._run_forward = False

    def increase_fps(self):
        self.fps = min(self.fps + 3, max(FASTEST_REPLAY, self._movie_fps))

    def decrease_fps(self):
        self.fps = max(self.fps - 3, min(SLOWEST_REPLAY, self._movie_fps))

    def set_current_frame_delta(self, delta: int):
        self.frameNo = max(0, min(self.frameNo + delta, self.length))

    def set_stop(self):
        self._run_movie = False
        self.frameNo = 0
