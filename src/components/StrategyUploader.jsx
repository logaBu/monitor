import React, { useState } from 'react';
import { Upload, FileCode, CheckCircle, AlertCircle } from 'lucide-react';

const StrategyUploader = ({ onUploadSuccess }) => {
    const [file, setFile] = useState(null);
    const [status, setStatus] = useState('');

    const handleFileChange = (e) => {
        if (e.target.files) {
            setFile(e.target.files[0]);
        }
    };

    const handleUpload = async () => {
        if (!file) return;

        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch('http://localhost:8000/api/upload', {
                method: 'POST',
                body: formData,
            });

            if (response.ok) {
                const data = await response.json();
                setStatus('success');
                if (onUploadSuccess) onUploadSuccess(data.filename);
                setTimeout(() => setStatus(''), 3000);
            } else {
                setStatus('error');
            }
        } catch (error) {
            console.error('Upload failed:', error);
            setStatus('error');
        }
    };

    return (
        <div className="p-6 bg-slate-900 rounded-lg border border-slate-800 shadow-xl">
            <h2 className="text-xl font-bold text-white mb-4 flex items-center gap-2">
                <FileCode className="text-blue-500" />
                策略上传 (Strategy Upload)
            </h2>

            <div className="flex flex-col gap-4">
                <div className="flex items-center justify-center w-full">
                    <label htmlFor="dropzone-file" className="flex flex-col items-center justify-center w-full h-32 border-2 border-slate-700 border-dashed rounded-lg cursor-pointer bg-slate-800 hover:bg-slate-700 transition">
                        <div className="flex flex-col items-center justify-center pt-5 pb-6">
                            <Upload className="w-8 h-8 mb-3 text-slate-400" />
                            <p className="mb-2 text-sm text-slate-400"><span className="font-semibold">点击上传</span> 或拖拽文件</p>
                            <p className="text-xs text-slate-500">仅支持 Python (.py) 脚本</p>
                        </div>
                        <input id="dropzone-file" type="file" className="hidden" accept=".py" onChange={handleFileChange} />
                    </label>
                </div>

                {file && (
                    <div className="text-sm text-slate-300 bg-slate-800 p-2 rounded flex justify-between items-center">
                        <span>{file.name}</span>
                        <button
                            onClick={handleUpload}
                            className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-1 rounded text-sm transition"
                        >
                            上传
                        </button>
                    </div>
                )}

                {status === 'success' && (
                    <div className="flex items-center gap-2 text-green-500 text-sm">
                        <CheckCircle size={16} /> 上传成功！
                    </div>
                )}
                {status === 'error' && (
                    <div className="flex items-center gap-2 text-red-500 text-sm">
                        <AlertCircle size={16} /> 上传失败，请检查后端服务。
                    </div>
                )}
            </div>
        </div>
    );
};

export default StrategyUploader;
