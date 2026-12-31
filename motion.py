"""Quick CLI settings for the bundled f0e/blur v2.45 VapourSynth script."""
from fractions import Fraction
import json
from math import ceil


def motion_command(lib, path, video, fps, amount):
    rate = Fraction(video['avg_frame_rate'])
    if rate != Fraction(video['r_frame_rate']) or rate <= 0:
        raise ValueError('Motion requires constant frame rate. Turn motion off for this video.')
    if any(s.get('rotation') for s in video.get('side_data_list', [])):
        raise ValueError('Turn motion off for rotated video.')
    interpolate = int(rate / fps) * amount < 2
    target = max(4, ceil(2 / amount)) * fps if interpolate else fps
    if interpolate and target > 1200:
        raise ValueError('Increase blur amount to keep interpolation within 1200 fps.')
    if interpolate:
        print(f'SVP: {float(rate):g} -> {target} -> {fps} fps')
    settings = dict(blur=True, blur_amount=amount, blur_output_fps=fps, blur_weighting='equal',
                    blur_gamma=1, blur_weighting_gaussian_std_dev=1, blur_weighting_gaussian_mean=2,
                    blur_weighting_gaussian_bound='[0,2]', interpolate=interpolate, interpolated_fps=str(target),
                    interpolation_method='svp', pre_interpolate=False, manual_svp=False, svp_interpolation_preset='weak',
                    svp_interpolation_algorithm='13', interpolation_blocksize='8', interpolation_mask_area=0,
                    rife_gpu_index=0, gpu_decoding=False, gpu_interpolation=False, deduplicate=False,
                    timescale=False, filters=False)
    return [lib / 'vapoursynth/VSPipe.exe', '-c', 'y4m', '-a', 'video_path=' + path.as_posix(),
            '-a', f'fps_num={rate.numerator}', '-a', f'fps_den={rate.denominator}', '-a', 'enable_lsmash=true',
            '-a', 'color_range=' + video.get('color_range', 'undefined'), '-a', 'settings=' + json.dumps(settings),
            lib / 'blur.py', '-']
