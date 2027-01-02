"""Every API operation must answer hostile input with a client error, never a server error.

The requests are built from the app's own OpenAPI schema, so new endpoints are covered automatically.
"""
import json,os,sys,tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

# Import a private copy of the app, then put back whatever other test modules loaded.
os.environ['APP_DB']=str(Path(tempfile.mkdtemp(prefix='hostile-'))/'test.db')
os.environ['OWNER_SETUP_TOKEN']='test-only-setup-token-1234567890123'
_previous=sys.modules.pop('main',None)
import main
if _previous is not None:
    sys.modules['main']=_previous

HOSTILE={
    'huge integer':2**70,
    'infinity':float('inf'),
    'unpaired surrogate':'\ud800',
    'NUL character':'a\x00b',
    'very long text':'x'*20000,
    'wrong type':[{}],
}


@pytest.fixture(scope='module')
def client():
    owner={'username':'qaowner','password':'DemoPassword123!'}
    with TestClient(main.app,raise_server_exceptions=False) as test_client:
        test_client.post('/api/auth/register',json={**owner,'setup_token':os.environ['OWNER_SETUP_TOKEN']})
        assert test_client.post('/api/auth/login',json=owner).status_code==200
        yield test_client


def body_for(schema,definitions,value):
    """Fill every field of a request body with the hostile value, keeping the object shape."""
    if '$ref' in schema:
        schema=definitions[schema['$ref'].rsplit('/',1)[-1]]
    if 'properties' in schema:
        return {name:body_for(field,definitions,value) for name,field in schema['properties'].items()}
    if schema.get('type')=='array' and schema.get('items',{}).get('$ref'):
        return [body_for(schema['items'],definitions,value)]
    return value


@pytest.mark.parametrize('label',HOSTILE)
def test_no_operation_returns_a_server_error(client,label):
    value=HOSTILE[label]
    text=value if isinstance(value,str) else str(value)
    spec=main.app.openapi()
    definitions=spec.get('components',{}).get('schemas',{})
    failures=[]
    for path,operations in spec['paths'].items():
        if path.startswith('/api/auth/'):
            continue
        for method,operation in operations.items():
            url,query=path,{}
            for parameter in operation.get('parameters',[]):
                if parameter['in']=='path':
                    url=url.replace('{'+parameter['name']+'}',str(2**70) if label=='huge integer' else '1')
                elif parameter['in']=='query' and '\ud800' not in text:
                    query[parameter['name']]=text[:2000]
            request={'params':query}
            body=operation.get('requestBody',{}).get('content',{}).get('application/json')
            if body:
                request['content']=json.dumps(body_for(body['schema'],definitions,value))
                request['headers']={'Content-Type':'application/json'}
            response=client.request(method.upper(),url,**request)
            if response.status_code>=500:
                failures.append(f'{method.upper()} {path}')
    assert not failures,f'server error for {label}: {failures}'


def test_pages_still_load_afterwards(client):
    for path,operations in main.app.openapi()['paths'].items():
        if 'get' in operations and '{' not in path:
            assert client.get(path).status_code<500,path


def test_validation_errors_are_readable_text(client):
    response=client.post('/api/items',json={})
    assert response.status_code==422
    assert isinstance(response.json()['detail'],str)
    assert 'required' in response.json()['detail'].lower()
