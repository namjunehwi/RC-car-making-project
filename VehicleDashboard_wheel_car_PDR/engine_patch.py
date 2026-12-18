
# =====================================================================
# 엔진 RPM 소리: 처음에 만들었던 부드러운 실시간 합성 엔진음 (numpy + sounddevice)
# 계기판의 원래 엔진음(PlaySound 한 채널)은 끄고, 이 소리를 따로 재생한다.
# 그래서 방향지시등/비상등/경적과 동시에 나도 엔진음이 끊기지 않는다.
# P 모드에서 엑셀을 밟으면 RPM이 올라가며 소리도 올라간다. 필요 패키지: pip install numpy sounddevice
# =====================================================================
import threading as _eth
try:
    import numpy as _enp
    import sounddevice as _esd
    _ENGINE_IMPORT_ERROR = ''
except Exception as _engine_error:
    _enp = None
    _esd = None
    _ENGINE_IMPORT_ERROR = str(_engine_error)

ENGINE_SAMPLE_RATE = 44100
ENGINE_CYLINDERS = 4        # 4기통 느낌 (6으로 하면 더 부드럽고 높은 소리)
ENGINE_IDLE_RPM = 900.0     # 가상 RPM 0%에 해당하는 엔진 회전수
ENGINE_MAX_RPM = 6500.0     # 가상 RPM 100%에 해당하는 엔진 회전수
ENGINE_VOLUME = 0.30        # RPM 최대일 때 소리 크기
ENGINE_IDLE_VOLUME = 0.0    # RPM 0일 때 공회전 소리 크기 (0 = 무음, 0.05 정도면 공회전 소리가 남)
ENGINE_NOISE = 1.0          # 흡기/배기 바람 소리 비율 (0이면 순수 배음만)


class EngineSound:
    """4행정 엔진 느낌의 실시간 합성음.
    점화 주파수(= 회전수 / 60 x 기통수 / 2)의 배음을 배기관 공명(formant) 모양으로 섞고,
    RPM이 높을수록 밝아지게 하며, 실린더 불균형 떨림과 흡기 바람 소리를 더한다."""
    def __init__(self):
        self._lock = _eth.Lock()
        self._target = 0.0
        self._rpm = 0.0
        self._phase = 0.0
        self._jitter = 0.0
        self._stream = None
        self.mute = False
        rng = _enp.random.RandomState(7) if _enp is not None else None
        self._rng = rng
        self._phi = rng.uniform(0, 2 * _enp.pi, 64) if rng is not None else None

    def start(self):
        if _esd is None or _enp is None:
            return False
        try:
            self._stream = _esd.OutputStream(samplerate=ENGINE_SAMPLE_RATE, channels=1, dtype='float32',
                                             blocksize=512, callback=self._callback)
            self._stream.start()
            return True
        except Exception:
            self._stream = None
            return False

    def stop(self):
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    def update(self, rpm):
        """rpm: 0.0 ~ 1.0"""
        with self._lock:
            self._target = min(1.0, max(0.0, rpm))

    def render(self, n):
        np_ = _enp
        with self._lock:
            target = self._target
        prev = self._rpm
        # 엔진은 관성이 있어서 올라갈 때보다 내려갈 때 더 천천히 변한다
        new = prev + (target - prev) * (0.18 if target > prev else 0.07)
        self._rpm = new
        rpms = np_.linspace(prev, new, n)
        erpm = ENGINE_IDLE_RPM + (ENGINE_MAX_RPM - ENGINE_IDLE_RPM) * rpms
        self._jitter = 0.9 * self._jitter + 0.1 * float(self._rng.randn()) * 0.012
        fire = erpm / 60.0 * ENGINE_CYLINDERS / 2.0 * (1.0 + self._jitter)   # 점화 주파수 (Hz)
        phase = self._phase + np_.cumsum(2 * np_.pi * fire / ENGINE_SAMPLE_RATE)
        self._phase = float(phase[-1] % (2 * np_.pi * 2))
        f_mean = float(fire.mean())
        bright = 600.0 + 1800.0 * new                        # RPM이 높을수록 밝은(고음 많은) 소리
        wave = np_.zeros(n)
        power = 0.0
        for k in range(1, 48):
            fk = k * f_mean
            if fk > 6000.0:
                break
            amp = k ** -0.75
            amp *= 1.0 + 2.8 * np_.exp(-((fk - 320.0) / 240.0) ** 2) + 2.2 * np_.exp(-((fk - 900.0) / 420.0) ** 2)
            amp *= np_.exp(-(fk / bright) ** 2)
            wave += amp * np_.sin(k * phase + self._phi[k])
            power += amp * amp
        wave /= np_.sqrt(max(power, 1e-9)) * 1.6
        wave *= 1.0 + 0.14 * np_.sin(0.5 * phase)             # 실린더마다 힘이 조금씩 달라 생기는 울렁임
        noise = self._rng.randn(n)
        noise = np_.convolve(noise, np_.ones(16) / 16.0, mode='same') * 4.0     # 저역 통과: 거친 바람 소리
        noise *= ENGINE_NOISE * (0.03 + 0.10 * rpms)
        out = (wave + noise) * (ENGINE_IDLE_VOLUME + (ENGINE_VOLUME - ENGINE_IDLE_VOLUME) * rpms ** 0.85)
        return np_.tanh(out * 1.4).astype(np_.float32)

    def _callback(self, outdata, frames, _time_info, _status):
        samples = self.render(frames)
        outdata[:, 0] = 0.0 if self.mute else samples
