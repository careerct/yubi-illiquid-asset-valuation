from src.backend.services.state import bootstrap,model

def test_repeated_prediction_returns_finite_values():
    df=bootstrap(); row=df.iloc[-1].to_dict()
    outputs=[model.predict(row) for _ in range(20)]
    assert len(outputs)==20
    assert all(value>0 for value in outputs)
