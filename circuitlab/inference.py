import json
from pathlib import Path

DEFAULT_ADAPTER = str(Path(__file__).resolve().parents[1] / 'models' / 'arduino-lora')

class Generator:
    def __init__(self,model_name='Qwen/Qwen2.5-Coder-1.5B-Instruct',adapter=DEFAULT_ADAPTER,revision=None,cpu=False):
        import torch
        from transformers import AutoTokenizer,AutoModelForCausalLM,BitsAndBytesConfig
        self.torch=torch
        if adapter:
            cfg=json.loads((Path(adapter)/'adapter_config.json').read_text(encoding='utf-8'))
            model_name=cfg['base_model_name_or_path']
            revision=revision or cfg.get('revision')
        revision=revision or ('2e1fd397ee46e1388853d2af2c993145b0f1098a' if model_name=='Qwen/Qwen2.5-Coder-1.5B-Instruct' else 'main')
        self.model_name=model_name;self.adapter=adapter
        tokenizer_path=adapter if adapter and (Path(adapter)/'tokenizer_config.json').exists() else model_name
        self.tokenizer=AutoTokenizer.from_pretrained(tokenizer_path,revision=revision,trust_remote_code=False)
        if self.tokenizer.pad_token_id is None:self.tokenizer.pad_token=self.tokenizer.eos_token
        use_gpu=torch.cuda.is_available() and not cpu
        options={'revision':revision,'trust_remote_code':False,'attn_implementation':'sdpa'}
        if use_gpu:
            dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
            options.update(device_map={'':0},dtype=dtype,quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=dtype))
        else:options.update(dtype=torch.float32)
        self.model=AutoModelForCausalLM.from_pretrained(model_name,**options)
        if adapter:
            from peft import PeftModel
            self.model=PeftModel.from_pretrained(self.model,adapter)
        self.model.eval();self.model.config.use_cache=True
    def generate(self,messages,max_new_tokens=1800):
        if type(max_new_tokens)!=int or not 1<=max_new_tokens<=2048:raise ValueError('max_new_tokens must be 1..2048')
        tokens=self.tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=True,return_tensors='pt')
        if tokens.shape[-1]>4096:raise ValueError('Prompt exceeds 4096 tokens; shorten request instead of silently truncating')
        tokens=tokens.to(self.model.device)
        with self.torch.inference_mode():
            out=self.model.generate(input_ids=tokens,attention_mask=self.torch.ones_like(tokens),max_new_tokens=max_new_tokens,do_sample=False,temperature=1.0,top_p=1.0,top_k=50,pad_token_id=self.tokenizer.pad_token_id,eos_token_id=self.tokenizer.eos_token_id)
        generated=out[0,tokens.shape[-1]:]
        return self.tokenizer.decode(generated,skip_special_tokens=True),len(generated)
