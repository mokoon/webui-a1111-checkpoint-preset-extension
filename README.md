# sd-webui-model-settings

체크포인트(모델)를 전환하면 해당 모델에 대해 저장해둔 생성 설정(스텝, CFG, 해상도, 샘플러, 스케줄러)을
txt2img / img2img UI에 자동으로 적용하는 A1111 확장.

## 사용법

확장기능-URL에서 설치-확장 기능의 git 리포 URL
https://github.com/mokoon/webui-a1111-checkpoint-preset-extension

설치 시 t2i 와 i2i에
<img width="909" height="95" alt="image" src="https://github.com/user-attachments/assets/c4be7698-f47a-404c-bc01-f6453c895f61" />

가 생성되고

사용자가 사용할 모델별로 설정값을 지정 후 "현재 값을 모델에 저장"버튼을 누르면 체크포인트를 바꿀때 자동으로 해당 설정이 적용됨
