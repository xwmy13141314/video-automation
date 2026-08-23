#!/usr/bin/env python3
"""
视频自动化Web应用
提供友好的网页界面，用户可以直接在浏览器中使用
"""

import os
import sys
import json
import uuid
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename

# 添加scripts目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scripts'))

from scripts.data_structures import Script
from scripts.multi_scene_editor import MultiSceneEditor
from scripts.simple_tts import SimpleTTS
from scripts.preview_server import PreviewGenerator
from scripts.text_enhancer import TextEnhancer

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'outputs'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

# 确保输出目录存在
Path(app.config['UPLOAD_FOLDER']).mkdir(parents=True, exist_ok=True)

# 初始化核心组件
editor = MultiSceneEditor(default_scene_count=3)
tts = SimpleTTS()
preview_generator = PreviewGenerator()
text_enhancer = TextEnhancer()


@app.route('/')
def index():
    """主页"""
    return render_template('index.html')


@app.route('/api/enhance-text', methods=['POST'])
def enhance_text():
    """文本增强API"""
    try:
        data = request.json
        user_input = data.get('text', '')
        target_duration = data.get('targetDuration', '30秒')
        style = data.get('style', '轻松活泼')
        platform = data.get('platform', '抖音')

        if not user_input:
            return jsonify({'error': '请输入文本内容'}), 400

        # 增强文本
        result = text_enhancer.enhance_text(
            user_input,
            target_duration=target_duration,
            style=style,
            platform=platform
        )

        return jsonify(result)

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/upload-image', methods=['POST'])
def upload_image():
    """图片上传API"""
    try:
        if 'image' not in request.files:
            return jsonify({'error': '没有上传图片'}), 400

        file = request.files['image']
        if file.filename == '':
            return jsonify({'error': '没有选择文件'}), 400

        if file:
            # 生成安全的文件名
            filename = secure_filename(file.filename)
            image_id = str(uuid.uuid4())
            image_filename = f"{image_id}_{filename}"
            image_path = Path(app.config['UPLOAD_FOLDER']) / image_filename

            # 保存图片
            file.save(str(image_path))

            # 分析图片（可选）
            analysis = analyze_image(str(image_path))

            return jsonify({
                'success': True,
                'imageId': image_id,
                'filename': image_filename,
                'imageUrl': f"/api/images/{image_filename}",
                'analysis': analysis
            })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/images/<filename>')
def serve_image(filename):
    """提供图片文件"""
    try:
        image_path = Path(app.config['UPLOAD_FOLDER']) / secure_filename(filename)
        if image_path.exists():
            return send_file(str(image_path), mimetype='image/jpeg')
        return jsonify({'error': '图片文件不存在'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


def analyze_image(image_path: str) -> dict:
    """简单的图片分析"""
    try:
        from PIL import Image
        img = Image.open(image_path)

        return {
            'width': img.width,
            'height': img.height,
            'format': img.format,
            'size_kb': os.path.getsize(image_path) // 1024,
            'aspect_ratio': round(img.width / img.height, 2)
        }
    except:
        return {'error': '无法分析图片'}



def generate_script():
    """生成剧本API"""
    try:
        data = request.json
        text = data.get('text', '')
        scene_count = int(data.get('sceneCount', 3))

        if not text:
            return jsonify({'error': '请输入文本内容'}), 400

        # 生成剧本
        script = editor.create_script_from_text(text, scene_count)

        # 生成唯一ID
        script_id = str(uuid.uuid4())
        script_path = Path(app.config['UPLOAD_FOLDER']) / f"{script_id}.json"
        script.save(str(script_path))

        # 返回剧本数据
        return jsonify({
            'success': True,
            'scriptId': script_id,
            'script': script.to_dict()
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/generate-audio', methods=['POST'])
def generate_audio():
    """生成音频API"""
    try:
        data = request.json
        script_id = data.get('scriptId')

        if not script_id:
            return jsonify({'error': '缺少剧本ID'}), 400

        # 加载剧本
        script_path = Path(app.config['UPLOAD_FOLDER']) / f"{script_id}.json"
        if not script_path.exists():
            return jsonify({'error': '剧本不存在'}), 404

        script = Script.load(str(script_path))

        # 生成音频
        results = []
        for scene in script.scenes:
            audio_file = Path(app.config['UPLOAD_FOLDER']) / f"{script_id}_{scene.id}.mp3"

            result = tts.generate_audio(scene.voiceover, str(audio_file))

            if result.get('success'):
                scene.audio_path = str(audio_file)
                scene.duration = result['duration']

            results.append({
                'sceneId': scene.id,
                'success': result.get('success', False),
                'duration': result.get('duration'),
                'audioPath': f"/api/audio/{script_id}_{scene.id}.mp3" if result.get('success') else None,
                'error': result.get('error')
            })

        # 保存更新后的剧本
        script.save(str(script_path))

        return jsonify({
            'success': True,
            'results': results,
            'totalDuration': script.get_total_duration()
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/generate-preview', methods=['POST'])
def generate_preview():
    """生成预览HTML"""
    try:
        data = request.json
        script_id = data.get('scriptId')

        if not script_id:
            return jsonify({'error': '缺少剧本ID'}), 400

        # 加载剧本
        script_path = Path(app.config['UPLOAD_FOLDER']) / f"{script_id}.json"
        if not script_path.exists():
            return jsonify({'error': '剧本不存在'}), 404

        script = Script.load(str(script_path))

        # 生成预览HTML
        preview_html = preview_generator.generate_preview_html(script)

        # 保存预览文件
        preview_path = Path(app.config['UPLOAD_FOLDER']) / f"{script_id}_preview.html"
        with open(preview_path, 'w', encoding='utf-8') as f:
            f.write(preview_html)

        return jsonify({
            'success': True,
            'previewUrl': f"/api/preview/{script_id}"
        })

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/audio/<filename>')
def serve_audio(filename):
    """提供音频文件"""
    try:
        audio_path = Path(app.config['UPLOAD_FOLDER']) / secure_filename(filename)
        if audio_path.exists():
            return send_file(str(audio_path), mimetype='audio/mpeg')
        return jsonify({'error': '音频文件不存在'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/preview/<script_id>')
def serve_preview(script_id):
    """提供预览页面"""
    try:
        preview_path = Path(app.config['UPLOAD_FOLDER']) / f"{script_id}_preview.html"
        if preview_path.exists():
            with open(preview_path, 'r', encoding='utf-8') as f:
                return f.read()
        return jsonify({'error': '预览文件不存在'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/download/<script_id>')
def download_files(script_id):
    """下载生成的文件"""
    try:
        # 创建ZIP文件包含所有生成的内容
        import zipfile
        import io

        memory_file = io.BytesIO()
        with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:

            # 添加剧本文件
            script_path = Path(app.config['UPLOAD_FOLDER']) / f"{script_id}.json"
            if script_path.exists():
                zf.write(script_path, f"script.json")

            # 添加音频文件
            for audio_file in Path(app.config['UPLOAD_FOLDER']).glob(f"{script_id}_*.mp3"):
                zf.write(audio_file, audio_file.name)

            # 添加预览文件
            preview_path = Path(app.config['UPLOAD_FOLDER']) / f"{script_id}_preview.html"
            if preview_path.exists():
                zf.write(preview_path, f"preview.html")

        memory_file.seek(0)
        return send_file(
            memory_file,
            mimetype='application/zip',
            as_attachment=True,
            download_name=f'video_automation_{script_id[:8]}.zip'
        )

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/health')
def health():
    """健康检查"""
    return jsonify({'status': 'healthy', 'version': '1.0'})


if __name__ == '__main__':
    print("🌐 启动视频自动化Web应用...")
    print("📱 访问地址: http://localhost:5000")
    print("💡 按 Ctrl+C 停止服务器")

    app.run(debug=True, host='0.0.0.0', port=5000)
