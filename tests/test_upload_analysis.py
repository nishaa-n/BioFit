"""Validation and catalogue tests. These do not simulate AI identification."""
import io, json, pytest
from werkzeug.datastructures import FileStorage
from PIL import Image
from services import upload_analysis as service
from test_app import app, client, register

CAT=[{'id':1,'name':'Chicken Biryani','category':'Rice & Biryani','diet':'non-vegetarian','aliases':[],'grams':250,'unit':'serving','calories':480,'protein':24,'carbs':57,'fat':18},{'id':2,'name':'Vegetable Biryani','category':'Rice & Biryani','diet':'vegetarian','aliases':['Veg Biryani'],'grams':250,'unit':'serving','calories':360}]
def upload(data,name):return FileStorage(stream=io.BytesIO(data),filename=name)

def test_valid_photo_strips_metadata_and_bounds():
    data=io.BytesIO();Image.new('RGB',(1800,900),'red').save(data,'PNG')
    mime,raw=service.read_upload(upload(data.getvalue(),'meal.png'))
    assert mime=='image/jpeg' and Image.open(io.BytesIO(raw)).size==(1024,512)

@pytest.mark.parametrize('data,name',[(b'bad','meal.png'),(b'abc','meal.pdf'),(b'\x00abc','meal.txt'),(b'hi','meal.exe'),(b'','meal.csv')])
def test_invalid_files(data,name):
    with pytest.raises(ValueError):service.read_upload(upload(data,name))

def test_text_and_pdf_inputs():
    import pymupdf
    assert service.read_upload(upload(b'Chicken Biryani,150g','meal.csv'))==('text/plain','Chicken Biryani,150g')
    with pymupdf.open() as doc:
        doc.new_page();raw=doc.tobytes()
        mime,pages=service.read_upload(upload(raw,'meal.pdf'));assert mime=='application/pdf' and len(pages)==1
        assert Image.open(io.BytesIO(pages[0])).format=='JPEG'
        for _ in range(10):doc.new_page()
        with pytest.raises(ValueError):service.read_upload(upload(doc.tobytes(),'meal.pdf'))

@pytest.mark.parametrize('url',['https://cloud.example:443','http://example.com:11434','http://127.0.0.1:11434/path','http://user:pass@localhost:11434','http://localhost:11434?next=cloud'])
def test_remote_service_and_redirect_configuration_rejected(monkeypatch,url):
    monkeypatch.setenv('BIOFIT_OLLAMA_URL',url)
    assert not service.status()['configured']
    with pytest.raises(service.AnalysisUnavailable):service.configuration()

def test_default_no_api_keys_and_missing_service(monkeypatch):
    monkeypatch.setenv('BIOFIT_OLLAMA_URL','http://127.0.0.1:1')
    monkeypatch.delenv('BIOFIT_VISION_MODEL',raising=False)
    for key in ('OPENAI_API_KEY','GEMINI_API_KEY','BIOFIT_VISION_PROVIDER'):monkeypatch.setenv(key,'must-not-be-used')
    health=service.status()
    assert not health['configured'] and health['provider']=='ollama' and health['model']=='qwen2.5vl:3b'
    assert 'ollama serve' in health['message']
    with pytest.raises(service.AnalysisUnavailable):service.call_model('text/plain','a meal')

@pytest.mark.parametrize('model',['model:cloud','../../invalid model',''])
def test_cloud_or_invalid_models_rejected(monkeypatch,model):
    monkeypatch.setenv('BIOFIT_VISION_MODEL',model)
    assert not service.status()['configured']

def test_catalogue_matcher_alternatives_and_portions():
    # Catalogue matcher inputs exercise name matching only; no AI response or inference is mocked.
    result=service.map_foods({'foods':[{'name':'Biryani','category':'Rice','grams':150,'confidence':'low'},{'name':'Veg Biryani','grams':None},{'name':'Unfamiliar dish','grams':80}]},CAT)
    assert result['detected'][0]['estimated_unit']=='g'
    assert len(result['detected'][0]['alternatives'])==2
    assert {a['diet'] for a in result['detected'][0]['alternatives']}=={'vegetarian','non-vegetarian'}
    assert result['detected'][1]['food_id']==2 and result['detected'][1]['estimated_unit']=='serving'
    assert result['detected'][0]['confidence'] is None
    assert len(result['unmatched'])==1 and result['confirmation_required']
    for grams in (True,float('nan'),-20,3000):
        with pytest.raises(service.AnalysisUnavailable):service.map_foods({'foods':[{'name':'Chicken Biryani','grams':grams}]},CAT)

def test_upload_api_failure_auth_csrf_and_history(client):
    assert client.get('/api/food/upload-status').status_code==401
    register(client);token=client.get('/api/session').json['csrf']
    def send(csrf=True):return client.post('/api/food/analyze-upload',data={'file':(io.BytesIO(b'food list'),'meal.txt')},headers={'X-CSRF-Token':token} if csrf else {})
    assert send(False).status_code==403
    result=send();assert result.status_code==503 and 'ollama' in result.json['error'].lower()
    assert client.get('/api/meals').json==[]
