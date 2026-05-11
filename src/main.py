from docTreeUtil import DocTree


def main():
   
    dt = DocTree("./data_raw/mkg.pdf")
    summaryTree =  dt.load() 
    if not summaryTree:
        print("could not load summaryTree")
        return
    while True:
        input()
        query = input("ask question : ")
        answer =  dt.get_answer(query.strip())
        print(answer)
        is_y = input("Press Y to continue (any other key to exit) ").lower()
        if not is_y:
            break

    

if __name__=="__main__":
    main()