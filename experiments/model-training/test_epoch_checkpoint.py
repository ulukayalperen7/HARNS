import random

import pytest
from epoch_checkpoint import EpochCheckpoint, restore_epoch, save_epoch

torch = pytest.importorskip("torch")


def train(path, *, resume=False, end=4):
    random.seed(19)
    torch.manual_seed(3)
    model = torch.nn.Linear(2, 1)
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.001)
    scheduler = torch.optim.lr_scheduler.ConstantLR(optimizer, factor=1.0)
    committed = []
    checkpoint = EpochCheckpoint(path, "test-run", lambda: committed.append(1), resume=resume)
    state = restore_epoch(
        torch,
        checkpoint,
        model,
        optimizer,
        scheduler,
        lambda m, weights: m.load_state_dict(weights),
        7,
        2,
    )
    if state is None:
        progress, order, start = [], [2, 3, 4, 1, 0, 5, 6], 0
        save_epoch(
            torch,
            checkpoint,
            model,
            optimizer,
            scheduler,
            lambda m: m.state_dict(),
            step=0,
            cursor=0,
            order=order,
            progress=progress,
            baseline={},
        )
    else:
        progress, order, start = state["progress"], state["order"], state["step"]
    for step in range(start, end):
        for index in order[step * 2 : (step + 1) * 2]:
            (model(torch.rand(2)) - (random.random() + index)).square().backward()
        optimizer.step()
        optimizer.zero_grad(set_to_none=True)
        scheduler.step()
        progress.append({"step": step + 1})
        save_epoch(
            torch,
            checkpoint,
            model,
            optimizer,
            scheduler,
            lambda m: m.state_dict(),
            step=step + 1,
            cursor=min(2 * (step + 1), 7),
            order=order,
            progress=progress,
            baseline={},
        )
    return model, optimizer, scheduler, committed


def test_interrupted_epoch_continues_bit_identically(tmp_path):
    full, opt, sched, _ = train(tmp_path / "full")
    train(tmp_path / "resume", end=2)
    resumed, resumed_opt, resumed_sched, commits = train(tmp_path / "resume", resume=True)
    assert len(commits) == 2
    for param, resumed_param in zip(full.parameters(), resumed.parameters(), strict=True):
        assert torch.equal(param, resumed_param)
    for left, right in zip(opt.state.values(), resumed_opt.state.values(), strict=True):
        assert all(torch.equal(left[key], right[key]) for key in left)
    assert sched.state_dict() == resumed_sched.state_dict()
    assert len(list((tmp_path / "resume").glob("state-*.bin"))) == 2
    assert len((tmp_path / "resume" / "progress.jsonl").read_text().splitlines()) == 4


def test_rejects_corruption_wrong_identity_and_accidental_restart(tmp_path):
    train(tmp_path, end=1)
    with pytest.raises(ValueError, match="explicit resume"):
        EpochCheckpoint(tmp_path, "test-run", lambda: None, resume=False)
    with pytest.raises(ValueError, match="identity"):
        EpochCheckpoint(tmp_path, "foreign-run", lambda: None, resume=True)
    checkpoint = EpochCheckpoint(tmp_path, "test-run", lambda: None, resume=True)
    with checkpoint.path.open("r+b") as stream:
        stream.seek(-1, 2)
        previous = stream.read(1)
        stream.seek(-1, 2)
        stream.write(bytes([previous[0] ^ 1]))
    with pytest.raises(ValueError, match="hash differs"):
        checkpoint.load(torch)
