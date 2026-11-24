import argparse
import importlib.metadata
import json
from pathlib import Path
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from circuitlab.training_data import rows,prepare,PadCollator

def metadata_path(value):
    """Keep local directory names out of shareable training metadata."""
    try:
        return Path(value).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return '<external-file>'

def main():
    p=argparse.ArgumentParser();p.add_argument('--config',default=str(ROOT/'configs/4070_laptop.json'));p.add_argument('--train',default=str(ROOT/'data/processed/train.jsonl'));p.add_argument('--validation',default=str(ROOT/'data/processed/validation.jsonl'));p.add_argument('--output',default=str(ROOT/'outputs/arduino-lora'));p.add_argument('--audit-only',action='store_true');p.add_argument('--allow-drop',action='store_true');p.add_argument('--max-steps',type=int,default=-1);p.add_argument('--resume');p.add_argument('--disable-thermal-guard',action='store_true');a=p.parse_args()
    cfg=json.loads(Path(a.config).read_text());out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    from transformers import AutoTokenizer,AutoConfig
    base_config=AutoConfig.from_pretrained(cfg['model_name'],revision=cfg['revision'],trust_remote_code=False)
    revision=getattr(base_config,'_commit_hash',None) or cfg['revision']
    tokenizer=AutoTokenizer.from_pretrained(cfg['model_name'],revision=revision,trust_remote_code=False)
    if tokenizer.pad_token_id is None:tokenizer.pad_token=tokenizer.eos_token
    train,train_audit=prepare(rows(a.train),tokenizer,cfg['max_seq_length'])
    val,val_audit=prepare(rows(a.validation),tokenizer,cfg['max_seq_length'])
    audit={'model':cfg['model_name'],'resolved_revision':revision,'max_length':cfg['max_seq_length'],'train':train_audit,'validation':val_audit,'loss':'assistant tokens only; no partial/truncated JSON targets'}
    (out/'token_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(audit,ensure_ascii=False,indent=2))
    if a.audit_only:return
    if not train or not val:raise RuntimeError('Empty training/validation split after token-length filtering')
    if not a.allow_drop and any(len(x['skipped'])/max(1,x['total'])>0.15 for x in [train_audit,val_audit]):raise RuntimeError('More than 15% overlength samples; fix data/length or explicitly use --allow-drop. Never truncate JSON.')
    import torch
    from transformers import AutoModelForCausalLM,BitsAndBytesConfig,Trainer,TrainingArguments,TrainerCallback,set_seed
    from peft import LoraConfig,get_peft_model,prepare_model_for_kbit_training
    from circuitlab.thermal import gpu_temperature,wait_until_cool
    if not torch.cuda.is_available():raise RuntimeError('This training configuration requires an NVIDIA CUDA GPU. Data preparation works without one.')
    if torch.cuda.device_count()!=1:print('Using visible CUDA device 0. For reliable temperature mapping expose only the laptop GPU.')
    set_seed(cfg['seed']);torch.set_num_threads(4)
    if not a.disable_thermal_guard:
        print(f'Initial GPU temperature: {gpu_temperature():.0f} C')
        wait_until_cool(cfg['max_temp'],cfg['resume_temp'])
    dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    quant=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=dtype)
    model=AutoModelForCausalLM.from_pretrained(cfg['model_name'],revision=revision,quantization_config=quant,device_map={'':0},torch_dtype=dtype,attn_implementation='sdpa',trust_remote_code=False)
    model.config.use_cache=False
    model=prepare_model_for_kbit_training(model,use_gradient_checkpointing=True,gradient_checkpointing_kwargs={'use_reentrant':False})
    model=get_peft_model(model,LoraConfig(task_type='CAUSAL_LM',r=cfg['lora_r'],lora_alpha=cfg['lora_alpha'],lora_dropout=cfg['lora_dropout'],target_modules='all-linear',bias='none'))
    model.print_trainable_parameters()
    class Cooler(TrainerCallback):
        def on_step_begin(self,args,state,control,**kwargs):
            if not a.disable_thermal_guard:wait_until_cool(cfg['max_temp'],cfg['resume_temp'])
            if state.global_step>0 and state.global_step%cfg['cooldown_every']==0:time.sleep(cfg['cooldown_seconds'])
        def on_prediction_step(self,args,state,control,**kwargs):
            if not a.disable_thermal_guard:wait_until_cool(cfg['max_temp'],cfg['resume_temp'])
    training=TrainingArguments(output_dir=str(out/'checkpoints'),logging_dir=str(out/'checkpoints/runs'),run_name='arduino-lora',num_train_epochs=cfg['epochs'],max_steps=a.max_steps,
        per_device_train_batch_size=1,per_device_eval_batch_size=1,gradient_accumulation_steps=cfg['gradient_accumulation_steps'],
        learning_rate=cfg['learning_rate'],warmup_ratio=0.05,lr_scheduler_type='cosine',max_grad_norm=1.0,
        bf16=dtype==torch.bfloat16,fp16=dtype==torch.float16,optim='adamw_torch',
        gradient_checkpointing=True,gradient_checkpointing_kwargs={'use_reentrant':False},
        logging_steps=1,eval_strategy='epoch',save_strategy='epoch',save_total_limit=2,
        load_best_model_at_end=True,metric_for_best_model='eval_loss',greater_is_better=False,
        report_to='none',remove_unused_columns=False,dataloader_num_workers=0,seed=cfg['seed'],label_names=['labels'])
    trainer=Trainer(model=model,args=training,train_dataset=train,eval_dataset=val,processing_class=tokenizer,data_collator=PadCollator(tokenizer.pad_token_id),callbacks=[Cooler()])
    metadata={**cfg,'resolved_revision':revision,'training_file':metadata_path(a.train),'validation_file':metadata_path(a.validation),
              'packages':{k:importlib.metadata.version(k) for k in ['torch','transformers','peft','accelerate','bitsandbytes']},
              'gpu':torch.cuda.get_device_name(0),'temperature_guard_enabled':not a.disable_thermal_guard}
    (out/'run_config.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
    try:
        result=trainer.train(resume_from_checkpoint=a.resume or None)
        trainer.save_model(str(out));tokenizer.save_pretrained(out);trainer.save_metrics('train',result.metrics)
    except BaseException:
        # This adapter can be inspected/used for inference; optimizer state is only
        # resumable from completed Trainer checkpoint directories.
        trainer.save_model(str(out/'interrupted-adapter'));tokenizer.save_pretrained(out/'interrupted-adapter')
        (out/'interrupted-adapter'/'run_config.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')
        raise
    print('Saved adapter:',out)

if __name__=='__main__':main()
