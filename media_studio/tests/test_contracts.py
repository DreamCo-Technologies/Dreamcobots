import os
import pytest
import torch

from core.consent_vault import ConsentVault, ConsentVaultError
from engines.image_diffusion import ImageLatentVAE, MultiSubjectImageDiT
from engines.video_generator import SpatioTemporalVideoDiT
from engines.lip_sync import AudioLipSyncNet


def test_image_vae_shape():
    model=ImageLatentVAE()
    x=torch.randn(2,3,256,256)
    z=model.encode(x)
    assert z.shape==(2,4,32,32)
    assert model.decode(z).shape==x.shape


def test_image_dit_shape():
    model=MultiSubjectImageDiT(dim=96,depth=1,max_tokens=256)
    z=torch.randn(2,4,32,32); t=torch.rand(2); tokens=torch.randint(0,512,(2,8)); faces=torch.randn(2,2,512)
    assert model(z,t,tokens,faces).shape==z.shape


def test_video_shape_and_anchor():
    model=SpatioTemporalVideoDiT(num_frames=2,dim=32)
    key=torch.randn(1,4,8,8)
    clip=model.generate_clip(key,steps=1)
    assert clip.shape==(1,2,4,8,8)
    assert torch.equal(clip[:,0],key)


def test_lipsync_shape():
    model=AudioLipSyncNet()
    face=torch.randn(1,3,128,128); mel=torch.randn(1,80,16)
    assert model(face,face,mel).shape==face.shape


def test_vault_requires_secret(monkeypatch,tmp_path):
    monkeypatch.delenv("DREAMCO_VAULT_KEY",raising=False)
    with pytest.raises(ConsentVaultError):
        ConsentVault(str(tmp_path/"v.db"),str(tmp_path/"vault"))


def test_friend_must_redeem_and_can_revoke(monkeypatch,tmp_path):
    monkeypatch.setenv("DREAMCO_VAULT_KEY","x"*48)
    vault=ConsentVault(str(tmp_path/"v.db"),str(tmp_path/"vault"))
    invite=vault.create_friend_invite("owner","project")
    with pytest.raises(PermissionError):
        vault.redeem_friend_invite(invite,"friend","Friend",voice_emb=torch.ones(1,256),explicit_consent=False)
    identity=vault.redeem_friend_invite(invite,"friend","Friend",voice_emb=torch.ones(1,256),explicit_consent=True)
    loaded=vault.load_verified_embeddings(identity,"project")
    assert torch.equal(loaded["voice_emb"],torch.ones(1,256))
    vault.revoke(identity,"friend")
    with pytest.raises(PermissionError):
        vault.load_verified_embeddings(identity,"project")
