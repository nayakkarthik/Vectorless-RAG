from pageindex import PageIndexClient
from langchain_ollama import OllamaLLM
from dotenv import load_dotenv
from pathlib import Path
import os, time , json


load_dotenv()

class DocTree:
    pathToDoc:Path
    pathToTreeJson:Path
    doc_tree : None

    def __init__(self,pathToDoc:str):
        self.pathToDoc = Path(pathToDoc)
        if not os.path.exists(self.pathToDoc):
            raise FileNotFoundError("The input doc is missing")
        self.pathToTreeJson = self.pathToDoc.with_suffix('').with_name(f"{self.pathToDoc.stem}-tree.json")
        


    def load(self):
        
        if os.path.exists(self.pathToTreeJson):
            with open(self.pathToTreeJson,'r') as f: 
               pageindex_tree = json.load(f) 
               self.doc_tree = pageindex_tree
            return pageindex_tree
        return self.__upload_document__()
       
    def __upload_document__(self):
        pageIndexKey = os.getenv("PAGE_INDEX_KEY")
        pi_client = PageIndexClient(api_key=pageIndexKey)
        result = pi_client.submit_document(self.pathToDoc.as_posix())
        doc_id = result["doc_id"]
        print(f"document uploaded {doc_id}")
        print("⏳ Building tree index...") 
        isDocProccessed = False
        while True:
            status_res = pi_client.get_document(doc_id)
            status = status_res.get("status")
            print(f"status : {status}")

            if status == "completed":
                print('Document processing completed')
                isDocProccessed = True
                break
            if status == "failed":
                print('Document processing failed')
                break
            time.sleep(5)
        print(f"document processed = {isDocProccessed}")
        tree_result = pi_client.get_tree(doc_id=doc_id,node_summary=True)
        pageindex_tree = tree_result.get("result",[])
        with open(self.pathToTreeJson,'w') as f:
            json.dump(pageindex_tree,f,indent=4)
        self.doc_tree = pageindex_tree
        return pageindex_tree

    def get_answer(self,userQuery:str) -> str:
        modelName = os.getenv("LLM_MODEL_NAME")

        def commpress(nodes):
            out = []
            for n in nodes:
                entity = {
                    "node_id":n["node_id"],
                    "page":n.get("page_index","?"),
                    "summary":n.get("summary","")[:150]
                }
                if n.get("nodes"):
                    entity["children"]=commpress(n["nodes"])
                out.append(entity)
            return out
        compressed_tree = commpress(self.doc_tree)

        prompt = f""" 
        You are a JSON extraction bot. 
        Reply ONLY in this exact json format mentioned below (and nothing else):
        {{
        "node_IDs" : ["node_id1","node_id2","node_id3"],
        }}

        -------------
        NO EXPLANATIONS. NO CODE. NO TEXT. ONLY JSON.
        -------------

        
        you are given a query and a documents tree structure (like a table of content).
        your task : identify which node IDs most likely contains the answer to the query.
        Query : {userQuery}

        Document Tree : {json.dumps(compressed_tree,indent=2)}
        node_id is the tag being used in the document.
        """     
        print("finding relevant section using llm...")
        ollama = OllamaLLM(model=os.getenv("LLM_MODEL_NAME"),
                           base_url=os.getenv("OLLAMA_HOST"),
                           temperature=0.4)
        result = ollama.invoke(prompt)
        response = json.loads(result) 
        node_IDs = response.get("node_IDs")
        context_nodes =  self.get_contexts(node_IDs,self.doc_tree)

        context_strs=[]
        for context_node in context_nodes:
            context_strs.append(
                f"[Section : {context_node['title']} | Page {context_node['page_index']}]"
                f"{context_node.get('text','Content not avaiable')}"
            )

        context = "\n\n---\n\n".join(context_strs)
        final_prompt = f""" You are a expect document analyst.
        Answer the question using ONLY the provide context.
        For every claim you make, cite the section title and page number in parentheses.
        Be precise and consise.
        Do not mention anything about document being attached other than answer.

        Question : {userQuery}
        Context : {context}
        Answer : 
        """
        print("finding final answer ...")
        answer = ollama.invoke(final_prompt)
        return answer
    
    def get_contexts(self,node_ids:list[str],nodes)->list:
        found = []
        for node in nodes:
            if node["node_id"] in node_ids:
                found.append(node)
            if node.get("nodes"):
                found.extend(self.get_contexts(node_ids,node["nodes"]))
        return found

        
